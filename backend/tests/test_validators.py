from pathlib import Path

import pytest
import zipfile

from tools.validators import FileValidationError, validate_uploaded_file


def test_validates_minimal_vcf(tmp_path: Path):
    vcf = tmp_path / "study.vcf"
    vcf.write_text("##fileformat=VCFv4.3\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1\n", encoding="utf-8")
    assert validate_uploaded_file(vcf, "vcf") == []


def test_rejects_invalid_vcf_header(tmp_path: Path):
    vcf = tmp_path / "study.vcf"
    vcf.write_text("not a vcf\n", encoding="utf-8")
    with pytest.raises(FileValidationError):
        validate_uploaded_file(vcf, "vcf")


def test_validates_plink_bed_magic(tmp_path: Path):
    bed = tmp_path / "input.bed"
    bed.write_bytes(b"\x6c\x1b\x01\x00")
    assert validate_uploaded_file(bed, "plink_bed") == []


def test_rejects_bad_bim_shape(tmp_path: Path):
    bim = tmp_path / "input.bim"
    bim.write_text("1 rs1 0 100\n", encoding="utf-8")
    with pytest.raises(FileValidationError):
        validate_uploaded_file(bim, "plink_bim")


def test_validates_fastq_and_archive(tmp_path: Path):
    fastq = tmp_path / "reads.fastq"
    fastq.write_text("@read1\nACGT\n+\nIIII\n", encoding="utf-8")
    assert validate_uploaded_file(fastq, "fastq") == []

    archive = tmp_path / "reads.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.write(fastq, arcname="reads.fastq")
    assert validate_uploaded_file(archive, "fastq_archive") == []


def test_validates_sample_sheet_and_tx2gene(tmp_path: Path):
    sample_sheet = tmp_path / "samples.tsv"
    sample_sheet.write_text("sample_id\tcondition\tread1\nS1\tcontrol\tS1.fastq.gz\n", encoding="utf-8")
    assert validate_uploaded_file(sample_sheet, "sample_sheet") == []

    tx2gene = tmp_path / "tx2gene.tsv"
    tx2gene.write_text("transcript_id\tgene_id\nTX1\tGENE1\n", encoding="utf-8")
    assert validate_uploaded_file(tx2gene, "tx2gene") == []


def test_sample_sheet_allows_missing_condition_for_quantification_only(tmp_path: Path):
    sample_sheet = tmp_path / "samples_no_condition.tsv"
    sample_sheet.write_text("sample_id\tread1\tread2\nS1\tS1_R1.fastq.gz\tS1_R2.fastq.gz\n", encoding="utf-8")
    assert validate_uploaded_file(sample_sheet, "sample_sheet") == []
