"""Fayl konvertatsiya funksiyalari (Telegramga bog'liq emas, alohida sinash mumkin)."""
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

import pymupdf as fitz
from PIL import Image, ImageOps
from pdf2docx import Converter


def images_to_pdf(image_paths: list[Path], out_pdf: Path) -> Path:
    """Bir yoki bir nechta rasmni (JPG/PNG/WEBP...) bitta PDF ga yig'adi."""
    images = []
    for p in image_paths:
        img = Image.open(p)
        img = ImageOps.exif_transpose(img)  # telefon rasmlari yonboshlab qolmasin
        if img.mode != "RGB":
            img = img.convert("RGB")
        images.append(img)
    if not images:
        raise ValueError("Rasm yo'q")
    images[0].save(out_pdf, "PDF", save_all=True, append_images=images[1:], resolution=150)
    return out_pdf


def _soffice_bin() -> str:
    for name in ("soffice", "libreoffice"):
        path = shutil.which(name)
        if path:
            return path
    # Windows uchun odatiy joy
    win = r"C:\Program Files\LibreOffice\program\soffice.exe"
    if os.path.exists(win):
        return win
    raise RuntimeError("LibreOffice topilmadi. README dagi o'rnatish bo'limiga qarang.")


def office_to_pdf(doc_path: Path, out_dir: Path, timeout: int = 120) -> Path:
    """DOCX/DOC/ODT/RTF faylni LibreOffice orqali PDF ga o'giradi."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # Har bir chaqiruvga alohida profil: bir vaqtda bir nechta konvertatsiya ishlashi uchun
    profile = out_dir / "lo_profile"
    cmd = [
        _soffice_bin(),
        f"-env:UserInstallation={profile.resolve().as_uri()}",
        "--headless", "--convert-to", "pdf",
        "--outdir", str(out_dir), str(doc_path),
    ]
    subprocess.run(cmd, check=True, timeout=timeout,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out_pdf = out_dir / (doc_path.stem + ".pdf")
    if not out_pdf.exists():
        raise RuntimeError("LibreOffice PDF yaratmadi")
    return out_pdf


def pdf_to_images(pdf_path: Path, out_dir: Path, dpi: int = 150,
                  max_pages: int = 50) -> list[Path]:
    """PDF ning har bir sahifasini JPG rasmga aylantiradi."""
    out_dir.mkdir(parents=True, exist_ok=True)
    result = []
    with fitz.open(pdf_path) as doc:
        if doc.page_count > max_pages:
            raise ValueError(f"PDF juda katta: {doc.page_count} sahifa (ko'pi bilan {max_pages})")
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=dpi)
            out = out_dir / f"{pdf_path.stem}_{i:03d}.jpg"
            pix.save(out, jpg_quality=90)
            result.append(out)
    return result


def pdf_to_docx(pdf_path: Path, out_docx: Path) -> Path:
    """PDF ni tahrirlanadigan Word (DOCX) fayliga o'giradi."""
    cv = Converter(str(pdf_path))
    try:
        cv.convert(str(out_docx))
    finally:
        cv.close()
    return out_docx


def zip_files(files: list[Path], out_zip: Path) -> Path:
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.name)
    return out_zip
