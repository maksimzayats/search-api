"""Regenerate OCR only on request. Damage is reproducible, Vision may vary by OS."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.advisor_book.records import BUILD, TOOLS, File, digest, run

VISION = BUILD / "vision"
LANGUAGES = {
    "de": "de-DE",
    "en": "en-US",
    "fr": "fr-FR",
    "it": "it-IT",
    "pt": "pt-PT",
    "pl": "pl-PL",
}


@dataclass(frozen=True, kw_only=True)
class Damage:
    """Scan parameters applied to every page."""

    variant: str
    dpi: int
    angle: str
    quality: int
    blur: str = ""
    seed: int = 615

    def read(self, *, image: Path, language: str) -> str:
        """Rotate the grayscale raster, blur when requested, compress once and recognize."""
        jpeg = image.with_suffix(".jpg")
        blur = ["-blur", self.blur] if self.blur else []
        run(
            program="magick",
            arguments=[
                str(image),
                "-seed",
                str(self.seed),
                "-background",
                "white",
                "-rotate",
                self.angle,
                *blur,
                "-quality",
                str(self.quality),
                str(jpeg),
            ],
        )
        text = run(program=str(VISION), arguments=[str(jpeg), LANGUAGES[language]]).strip()
        if not text:
            raise ValueError(image)
        return text

    def scan(self, *, document: File) -> str:
        """Cache per PDF hash and damage condition for interrupted builds."""
        key = digest(path=document.path)
        cache = BUILD / f"{document.key}-{key}-{self.variant}.txt"
        if cache.exists():
            return cache.read_text()
        with TemporaryDirectory(dir=BUILD, prefix=self.variant) as directory:
            prefix = Path(directory) / document.key
            run(
                program="pdftoppm",
                arguments=["-gray", "-r", str(self.dpi), str(document.path), str(prefix)],
            )
            pages = [
                self.read(image=image, language=document.language)
                for image in sorted(Path(directory).glob("*.pgm"))
            ]
        result = "\f".join(pages)
        cache.write_text(result)
        return result


SETTINGS = (
    Damage(variant="ocr_mild", dpi=150, angle="0.45", quality=85),
    Damage(variant="ocr_bad", dpi=100, angle="2", quality=35, blur="0x0.4"),
)


def recognize(*, documents: list[File]) -> None:
    """Compile the supplied helper and run a bounded number of independent jobs."""
    run(program="swiftc", arguments=[str(TOOLS / "ocr.swift"), "-o", str(VISION)])
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [
            pool.submit(setting.scan, document=document)
            for document in documents
            if document.extension == "pdf"
            for setting in SETTINGS
        ]
        for task in tasks:
            task.result()
