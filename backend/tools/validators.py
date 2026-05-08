from __future__ import annotations

import gzip
import zipfile
from pathlib import Path


class FileValidationError(ValueError):
    pass


EXTENSIONS: dict[str, tuple[str, ...]] = {
    "plink_bed": (".bed",),
    "plink_bim": (".bim",),
    "plink_fam": (".fam",),
    "plink_ped": (".ped",),
    "plink_map": (".map",),
    "plink2_pgen": (".pgen",),
    "plink2_pvar": (".pvar", ".pvar.zst"),
    "plink2_psam": (".psam",),
    "vcf": (".vcf", ".vcf.gz"),
    "vcf_or_bcf": (".vcf", ".vcf.gz", ".bcf"),
    "vcf_or_bref3": (".vcf", ".vcf.gz", ".bref3"),
    "beagle_ref": (".bref3", ".vcf", ".vcf.gz"),
    "text_table": (".txt", ".tsv", ".csv", ".list", ".panel", ".map", ".assoc", ".cov", ".set", ".afreq", ".gz"),
    "dosage_table": (".txt", ".dosage", ".gz"),
    "variant_list": (".txt", ".list", ".snplist"),
    "variant_id_map": (".pvar", ".pvar.zst", ".bim", ".vcf", ".vcf.gz", ".bcf"),
    "sample_list": (".txt", ".list", ".sample"),
    "ref_panel": (".txt", ".panel"),
    "flare_model": (".model", ".txt"),
    "fasta": (".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz"),
    "phenotype_table": (".txt", ".tsv", ".csv", ".pheno"),
    "covariate_table": (".txt", ".tsv", ".csv", ".cov"),
    "gwas_summary": (".txt", ".tsv", ".csv", ".gz"),
    "metaxcan_model_db": (".db", ".sqlite", ".sqlite3"),
    "metaxcan_covariance": (".txt", ".tsv", ".gz"),
    "gene_annotation": (".txt", ".tsv", ".csv", ".bed"),
    "fastq": (".fastq", ".fq", ".fastq.gz", ".fq.gz"),
    "fastq_archive": (".zip",),
    "sample_sheet": (".txt", ".tsv", ".csv"),
    "tx2gene": (".txt", ".tsv", ".csv"),
    "gcta_grm_bin": (".grm.bin",),
    "gcta_grm_nbin": (".grm.n.bin",),
    "gcta_grm_id": (".grm.id",),
}


def suffixes(path: Path) -> str:
    lower = path.name.lower()
    if lower.endswith(".grm.n.bin"):
        return ".grm.n.bin"
    if lower.endswith(".grm.bin"):
        return ".grm.bin"
    if lower.endswith(".grm.id"):
        return ".grm.id"
    if lower.endswith(".vcf.gz"):
        return ".vcf.gz"
    if lower.endswith(".pvar.zst"):
        return ".pvar.zst"
    if lower.endswith(".fa.gz"):
        return ".fa.gz"
    if lower.endswith(".fasta.gz"):
        return ".fasta.gz"
    if lower.endswith(".fna.gz"):
        return ".fna.gz"
    if lower.endswith(".fastq.gz"):
        return ".fastq.gz"
    if lower.endswith(".fq.gz"):
        return ".fq.gz"
    return path.suffix.lower()


def validate_extension(path: Path, kind: str) -> None:
    allowed = EXTENSIONS.get(kind)
    if allowed and suffixes(path) not in allowed:
        raise FileValidationError(f"Expected {kind} file with one of {', '.join(allowed)}; got {path.name}.")


def open_text_maybe_gzip(path: Path):
    if path.name.lower().endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("rt", encoding="utf-8", errors="replace")


def first_nonempty_line(path: Path) -> str:
    with open_text_maybe_gzip(path) as handle:
        for line in handle:
            stripped = line.strip()
            if stripped:
                return stripped
    return ""


def column_count(path: Path) -> int:
    line = first_nonempty_line(path)
    return len(line.split()) if line else 0


def validate_vcf(path: Path) -> None:
    if suffixes(path) == ".bcf":
        with path.open("rb") as handle:
            if handle.read(3) != b"BCF":
                raise FileValidationError("BCF file did not start with the expected BCF magic bytes.")
        return
    with open_text_maybe_gzip(path) as handle:
        checked = 0
        saw_fileformat = False
        saw_chrom = False
        for line in handle:
            checked += 1
            if line.startswith("##fileformat=VCF"):
                saw_fileformat = True
            if line.startswith("#CHROM"):
                saw_chrom = True
                break
            if checked > 2000:
                break
    if not (saw_fileformat and saw_chrom):
        raise FileValidationError("VCF header validation failed; expected ##fileformat=VCF and #CHROM header lines.")


def validate_uploaded_file(path: Path, kind: str) -> list[str]:
    validate_extension(path, kind)

    if kind == "plink_bed":
        with path.open("rb") as handle:
            magic = handle.read(3)
        if magic != b"\x6c\x1b\x01":
            raise FileValidationError("PLINK BED magic bytes are invalid; expected SNP-major .bed file.")
    elif kind == "plink_bim":
        if column_count(path) < 6:
            raise FileValidationError("BIM file must have at least six columns on each data line.")
    elif kind == "plink_fam":
        if column_count(path) < 6:
            raise FileValidationError("FAM file must have at least six columns on each data line.")
    elif kind == "plink_ped":
        cols = column_count(path)
        if cols < 8 or (cols - 6) % 2 != 0:
            raise FileValidationError("PED file must contain six pedigree columns followed by allele pairs.")
    elif kind == "plink_map":
        cols = column_count(path)
        if cols not in {3, 4}:
            raise FileValidationError("PLINK map/genetic-map file should have three or four columns.")
    elif kind in {"vcf", "vcf_or_bcf"}:
        validate_vcf(path)
    elif kind == "vcf_or_bref3" and suffixes(path) != ".bref3":
        validate_vcf(path)
    elif kind == "beagle_ref" and suffixes(path) != ".bref3":
        validate_vcf(path)
    elif kind == "ref_panel":
        if column_count(path) < 2:
            raise FileValidationError("Flare reference-panel file must contain sample ID and panel name columns.")
    elif kind in {"plink2_psam", "plink2_pvar", "text_table", "dosage_table", "variant_list", "sample_list", "flare_model", "fasta", "gcta_grm_bin", "gcta_grm_nbin", "gcta_grm_id"}:
        if not path.exists() or path.stat().st_size == 0:
            raise FileValidationError("Uploaded file is empty.")
    elif kind == "variant_id_map":
        suffix = suffixes(path)
        if suffix in {".vcf", ".vcf.gz", ".bcf"}:
            validate_vcf(path)
        elif not path.exists() or path.stat().st_size == 0:
            raise FileValidationError("Uploaded file is empty.")
    elif kind in {"phenotype_table", "covariate_table"}:
        if column_count(path) < 2:
            raise FileValidationError("Phenotype/covariate tables must contain sample IDs plus at least one data column.")
    elif kind == "fastq":
        with open_text_maybe_gzip(path) as handle:
            lines = [handle.readline().rstrip("\n") for _ in range(4)]
        if len([line for line in lines if line != ""]) < 4:
            raise FileValidationError("FASTQ file is incomplete; expected at least one 4-line record.")
        if not lines[0].startswith("@"):
            raise FileValidationError("FASTQ validation failed; first record must start with '@'.")
        if not lines[2].startswith("+"):
            raise FileValidationError("FASTQ validation failed; third FASTQ line must start with '+'.")
        if len(lines[1]) != len(lines[3]):
            raise FileValidationError("FASTQ validation failed; sequence and quality lengths differ.")
    elif kind == "fastq_archive":
        try:
            with zipfile.ZipFile(path) as archive:
                members = [name for name in archive.namelist() if not name.endswith("/") and not name.startswith("__MACOSX/")]
        except zipfile.BadZipFile as exc:
            raise FileValidationError(f"FASTQ archive is not a valid ZIP file: {exc}") from exc
        if not members:
            raise FileValidationError("FASTQ archive ZIP is empty.")
        fastq_members = [name for name in members if name.lower().endswith((".fastq", ".fq", ".fastq.gz", ".fq.gz"))]
        if not fastq_members:
            raise FileValidationError("FASTQ archive ZIP must contain at least one .fastq/.fq/.fastq.gz/.fq.gz file.")
    elif kind == "sample_sheet":
        header = first_nonempty_line(path).replace(",", "\t").split()
        normalized = {column.lower().lstrip("#") for column in header}
        if "sample_id" not in normalized:
            raise FileValidationError("Sample sheet must include a sample_id column.")
        if not ({"read1", "fastq_1"} & normalized):
            raise FileValidationError("Sample sheet must include a read1 or fastq_1 column naming files inside the FASTQ archive.")
    elif kind == "tx2gene":
        header = first_nonempty_line(path).replace(",", "\t").split()
        normalized = {column.lower().lstrip("#") for column in header}
        if not {"transcript_id", "gene_id"}.issubset(normalized):
            raise FileValidationError("Transcript-to-gene mapping must contain transcript_id and gene_id columns.")
    elif kind == "gwas_summary":
        header = first_nonempty_line(path).replace(",", "\t").split()
        normalized = {column.lower().lstrip("#") for column in header}
        if not ({"snp", "id", "snpid", "rsid"} & normalized):
            raise FileValidationError("GWAS summary statistics must include a SNP/ID column.")
        if not ({"p", "pval", "pvalue", "zscore", "beta"} & normalized):
            raise FileValidationError("GWAS summary statistics must include a P, ZSCORE, or BETA column.")
    elif kind == "metaxcan_model_db":
        if path.stat().st_size == 0:
            raise FileValidationError("MetaXcan model database is empty.")
    elif kind == "metaxcan_covariance":
        header = first_nonempty_line(path).split()
        normalized = {column.upper() for column in header}
        if not {"GENE", "RSID1", "RSID2", "VALUE"}.issubset(normalized):
            raise FileValidationError("MetaXcan covariance file must have GENE, RSID1, RSID2, and VALUE columns.")
    elif kind == "gene_annotation":
        if column_count(path) < 3:
            raise FileValidationError("Gene annotation file must contain gene, chromosome, and position columns.")
    elif kind == "plink2_pgen":
        if path.stat().st_size == 0:
            raise FileValidationError("PGEN file is empty.")

    warnings: list[str] = []
    if path.stat().st_size == 0:
        raise FileValidationError("Uploaded file is empty.")
    return warnings
