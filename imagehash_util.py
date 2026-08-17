# imagehash_util.py
# Rasmlarning "barmoq izi" (perceptual hash) ni hisoblovchi va solishtiruvchi
# modul. Bu orqali xodim eski rasmni qayta yuborsa (hatto biroz siqilgan yoki
# kesilgan bo'lsa ham), tizim buni aniqlay oladi.
#
# Oddiy "average hash" (aHash) algoritmi ishlatiladi — tashqi kutubxona
# talab qilmaydi, faqat Pillow yetarli.

import io
from PIL import Image

HASH_SIZE = 8  # 8x8 = 64 bitli barmoq izi


def compute_image_hash(image_bytes: bytes) -> str:
    """Rasm baytlaridan 64 bitli hex ko'rinishidagi barmoq izini hisoblaydi."""
    img = Image.open(io.BytesIO(image_bytes)).convert("L")  # kulrang (grayscale)
    img = img.resize((HASH_SIZE, HASH_SIZE), Image.LANCZOS)
    pixels = list(img.getdata())
    avg = sum(pixels) / len(pixels)
    bits = "".join("1" if p >= avg else "0" for p in pixels)
    return format(int(bits, 2), "016x")


def hamming_distance(hash1: str, hash2: str) -> int:
    """Ikki barmoq izi orasidagi farq — 0 bo'lsa aynan bir xil, kattaroq son
    bo'lsa farq ko'proq. 64 bitdan iborat bo'lgani uchun 0-64 oralig'ida."""
    b1 = bin(int(hash1, 16))[2:].zfill(64)
    b2 = bin(int(hash2, 16))[2:].zfill(64)
    return sum(c1 != c2 for c1, c2 in zip(b1, b2))


def is_likely_duplicate(hash1: str, hash2: str, threshold: int = 8) -> bool:
    """
    Agar Hamming masofasi threshold'dan kichik bo'lsa, ikki rasm bir xil
    (yoki juda o'xshash — masalan siqilgan/biroz o'zgartirilgan) deb topiladi.
    threshold=8 — 64 bitning ~12%i — amaliyotda yaxshi natija beradi.
    """
    return hamming_distance(hash1, hash2) <= threshold
