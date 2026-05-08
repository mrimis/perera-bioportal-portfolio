#!/usr/bin/env python3
from __future__ import annotations

import argparse
import gzip
import os
import shutil
import sqlite3
import subprocess
import zipfile
from pathlib import Path


FLARE_VARIANTS = [
    ("1", 1000, "rs001", "A", "G"),
    ("1", 2000, "rs002", "C", "T"),
    ("1", 3000, "rs003", "G", "A"),
    ("1", 4000, "rs004", "T", "C"),
    ("1", 5000, "rs005", "A", "C"),
    ("1", 6000, "rs006", "G", "T"),
    ("1", 7000, "rs007", "C", "G"),
    ("1", 8000, "rs008", "T", "A"),
    ("1", 9000, "rs009", "A", "T"),
    ("1", 10000, "rs010", "G", "C"),
    ("1", 11000, "rs011", "C", "A"),
    ("1", 12000, "rs012", "T", "G"),
]

PLINK_VARIANTS = [
    ("1", 1000, "rs001", "A", "G"),
    ("1", 2000, "rs002", "C", "T"),
    ("1", 3000, "rs003", "G", "A"),
    ("1", 4000, "rs004", "T", "C"),
    ("1", 5000, "rs005", "A", "C"),
    ("1", 6000, "rs006", "G", "T"),
    ("1", 7000, "rs007", "C", "G"),
    ("1", 8000, "rs008", "T", "A"),
    ("X", 100000, "rsX001", "A", "C"),
    ("X", 2000000, "rsX002", "G", "T"),
    ("X", 5000000, "rsX003", "C", "T"),
    ("X", 156000000, "rsX004", "A", "G"),
]

PARTNER_VARIANTS = [
    ("Y", 13000, "rs101", "A", "G"),
    ("Y", 14000, "rs102", "C", "T"),
    ("Y", 15000, "rs103", "G", "A"),
    ("Y", 16000, "rs104", "T", "C"),
]

STUDY_SAMPLES = [f"ADM{idx:03d}" for idx in range(1, 13)]
REF_SAMPLES = [f"EUR{idx:03d}" for idx in range(1, 31)] + [f"AFR{idx:03d}" for idx in range(1, 31)]
STUDY_SAMPLE_METADATA = [
    ("FAM001", "ADM001", "0", "0", "1", "1"),
    ("FAM001", "ADM002", "0", "0", "2", "2"),
    ("FAM001", "ADM003", "ADM001", "ADM002", "1", "2"),
    ("FAM002", "ADM004", "0", "0", "1", "1"),
    ("FAM002", "ADM005", "0", "0", "2", "2"),
    ("FAM002", "ADM006", "ADM004", "ADM005", "2", "2"),
    ("FAM003", "ADM007", "0", "0", "1", "1"),
    ("FAM003", "ADM008", "0", "0", "2", "2"),
    ("FAM003", "ADM009", "ADM007", "ADM008", "1", "2"),
    ("FAM004", "ADM010", "0", "0", "1", "1"),
    ("FAM004", "ADM011", "0", "0", "2", "2"),
    ("FAM004", "ADM012", "ADM010", "ADM011", "2", "2"),
]
STUDY_METADATA_BY_SAMPLE = {sample: (family_id, father, mother, sex, phenotype) for family_id, sample, father, mother, sex, phenotype in STUDY_SAMPLE_METADATA}


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_fastq(path: Path, reads: list[tuple[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    opener = gzip.open if path.name.endswith(".gz") else open
    with opener(path, "wt", encoding="utf-8") as handle:
        for name, sequence in reads:
            quality = "I" * len(sequence)
            handle.write(f"@{name}\n{sequence}\n+\n{quality}\n")


def write_vcf(path: Path, samples: list[str], reference: bool = False, variants: list[tuple[str, int, str, str, str]] | None = None, pattern_offset: int = 0) -> None:
    variants = variants or FLARE_VARIANTS
    contigs = sorted({chrom for chrom, _pos, _var_id, _ref, _alt in variants})
    lines = [
        "##fileformat=VCFv4.2",
        "##FILTER=<ID=PASS,Description=\"All filters passed\">",
        "##FORMAT=<ID=GT,Number=1,Type=String,Description=\"Genotype\">",
    ]
    for contig in contigs:
        contig_length = 160000000 if contig == "X" else 250000
        lines.append(f"##contig=<ID={contig},length={contig_length}>")
    lines.append("#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t" + "\t".join(samples))
    patterns = [["0|0", "0|1", "1|1", "0|0"], ["0|1", "0|0", "1|1", "0|1"], ["1|1", "0|1", "0|0", "1|1"], ["0|0", "1|1", "0|1", "0|0"]]
    for idx, (chrom, pos, var_id, ref, alt) in enumerate(variants):
        if reference:
            genotypes = ["0|0" if sample.startswith("EUR") else "1|1" for sample in samples]
        else:
            row_pattern = patterns[(idx + pattern_offset) % len(patterns)]
            genotypes = [row_pattern[sample_idx % len(row_pattern)] for sample_idx, _sample in enumerate(samples)]
        lines.append(f"{chrom}\t{pos}\t{var_id}\t{ref}\t{alt}\t.\tPASS\t.\tGT\t" + "\t".join(genotypes))
    write_text(path, "\n".join(lines) + "\n")


def write_ped_map(prefix: Path, variants: list[tuple[str, int, str, str, str]] | None = None) -> None:
    variants = variants or PLINK_VARIANTS
    map_lines = []
    for chrom, pos, var_id, _ref, _alt in variants:
        map_lines.append(f"{chrom}\t{var_id}\t0\t{pos}")
    write_text(prefix.with_suffix(".map"), "\n".join(map_lines) + "\n")

    rows = []
    allele_patterns = [
        [("A", "A"), ("C", "T"), ("G", "A"), ("T", "T")],
        [("A", "G"), ("C", "C"), ("G", "G"), ("T", "C")],
        [("G", "G"), ("T", "T"), ("A", "A"), ("C", "C")],
        [("A", "A"), ("C", "C"), ("G", "A"), ("T", "C")],
    ]
    for sample_idx, (family_id, sample, father, mother, sex, phenotype) in enumerate(STUDY_SAMPLE_METADATA):
        fields = [family_id, sample, father, mother, sex, phenotype]
        alleles = []
        for var_idx, (_chrom, _pos, _var_id, ref, alt) in enumerate(variants):
            pair = allele_patterns[sample_idx % len(allele_patterns)][var_idx % 4]
            first = ref if pair[0] in {"A", "C", "G", "T"} else ref
            second = alt if pair[1] in {"A", "C", "G", "T"} and pair[1] != first else pair[1]
            alleles.extend([first, second])
        rows.append(" ".join(fields + alleles))
    write_text(prefix.with_suffix(".ped"), "\n".join(rows) + "\n")


def write_support_tables(root: Path) -> None:
    within_rows = ["FID\tIID\tPOP"]
    gxe_rows = ["FID\tIID\tENV\tAGE\tSEX\tPC1"]
    pheno_rows = ["FID\tIID\tTRAIT\tCASECTRL"]
    case_pheno_rows = ["FID\tIID\tCASECTRL"]
    gcta_pheno_rows = ["FID\tIID\tTRAIT"]
    gcta_qcovar_rows = ["FID\tIID\tAGE\tPC1"]
    gcta_covar_rows = ["FID\tIID\tSEX"]
    update_map_rows = []
    update_id_rows = []
    variant_list = []
    zero_cluster_rows = []
    for idx, (family_id, sample, _father, _mother, sex, phenotype) in enumerate(STUDY_SAMPLE_METADATA, start=1):
        pop = "POP_A" if idx <= 6 else "POP_B"
        within_rows.append(f"{family_id}\t{sample}\t{pop}")
        age = 35 + (idx * 3)
        pc1 = ((idx % 5) - 2) / 100
        env = 1 + (idx % 2)
        gxe_rows.append(f"{family_id}\t{sample}\t{env}\t{age}\t{sex}\t{pc1:.2f}")
        trait = 1.10 + (idx * 0.21) + (0.35 if idx % 3 == 0 else 0)
        pheno_rows.append(f"{family_id}\t{sample}\t{trait:.2f}\t{phenotype}")
        case_pheno_rows.append(f"{family_id}\t{sample}\t{phenotype}")
        gcta_pheno_rows.append(f"{family_id}\t{sample}\t{trait:.2f}")
        gcta_qcovar_rows.append(f"{family_id}\t{sample}\t{age}\t{pc1:.2f}")
        gcta_covar_rows.append(f"{family_id}\t{sample}\t{sex}")
        update_id_rows.append(f"{family_id}\t{sample}\tNEW{family_id}\tNEW{sample}")
        if idx <= 3:
            variant_list.append(sample)

    for chrom, pos, var_id, _ref, _alt in PLINK_VARIANTS[:4]:
        update_map_rows.append(f"{var_id}\t{pos + 111}")
    write_text(root / "within_clusters.tsv", "\n".join(within_rows) + "\n")
    write_text(root / "plink_covar.tsv", "\n".join(gxe_rows) + "\n")
    write_text(root / "plink_pheno.tsv", "\n".join(pheno_rows) + "\n")
    write_text(root / "plink_case_pheno.tsv", "\n".join(case_pheno_rows) + "\n")
    write_text(root / "gcta_pheno.tsv", "\n".join(gcta_pheno_rows) + "\n")
    write_text(root / "gcta_qcovar.tsv", "\n".join(gcta_qcovar_rows) + "\n")
    write_text(root / "gcta_covar.tsv", "\n".join(gcta_covar_rows) + "\n")
    write_text(root / "sample_keep_pairs.txt", "\n".join(f"{family_id}\t{sample}" for family_id, sample, *_rest in STUDY_SAMPLE_METADATA[:8]) + "\n")
    write_text(root / "sample_exclude_ids.txt", "\n".join(sample for _family_id, sample, *_rest in STUDY_SAMPLE_METADATA[-2:]) + "\n")
    write_text(root / "update_map.tsv", "\n".join(update_map_rows) + "\n")
    write_text(root / "update_ids.tsv", "\n".join(update_id_rows[:4]) + "\n")
    write_text(root / "flip_list.txt", "rs001\nrs002\n")
    write_text(root / "ld_snps.txt", "rs001\nrs002\n")
    write_text(root / "exclude_markers.txt", "rs003\nrs004\n")
    zero_cluster_rows.extend(["rs001\tPOP_A", "rs002\tPOP_B"])
    write_text(root / "zero_cluster_map.tsv", "\n".join(zero_cluster_rows) + "\n")
    write_text(root / "set_file.set", "SET_A\nrs001\nrs002\nrs003\nEND\n\nSET_B\nrs004\nrs005\nEND\n")
    write_text(root / "gene_regions.txt", "1\t900\t2600\tGENE1\n1\t2900\t5200\tGENE2\nX\t90000\t2500000\tGENEX\n")
    write_text(root / "attrib_ranges.tsv", "CHR\tSNP\tBP\tFEATURE\n1\trs001\t1000\tpromoter\n1\trs002\t2000\texon\nX\trsX001\t100000\tpar\n")
    write_text(root / "plink_score.tsv", "SNP\tA1\tSCORE\nrs001\tG\t0.10\nrs002\tT\t-0.20\nrs003\tA\t0.30\n")
    write_text(root / "plink2_score.tsv", "ID\tALLELE\tSCORE\nrs001\tG\t0.10\nrs002\tT\t-0.20\nrs003\tA\t0.30\n")
    write_text(root / "plink2_score_alt.tsv", "ID\tALLELE\tSCORE\nrs004\tC\t0.15\nrs005\tC\t-0.25\nrs006\tT\t0.20\n")
    write_text(root / "plink2_variant_score.tsv", "#FID\tIID\tWEIGHT\nFAM001\tADM001\t0.50\nFAM001\tADM002\t-0.25\nFAM001\tADM003\t0.75\nFAM002\tADM004\t0.10\n")
    write_text(root / "recover_map.bim", "\n".join(f"{chrom}\t{var_id}\t0\t{pos}\t{alt}\t{ref}" for chrom, pos, var_id, ref, alt in PLINK_VARIANTS) + "\n")
    write_text(root / "plink_reference.fa", ">1\n" + ("ACGT" * 5000) + "\n>X\n" + ("TGCA" * 40000000) + "\n")
    write_text(root / "meta_study1.tsv", "\n".join([
        "CHR\tSNP\tBP\tA1\tA2\tOR\tSE\tP\tNMISS",
        "1\trs001\t1000\tG\tA\t1.20\t0.10\t0.040\t120",
        "1\trs002\t2000\tT\tC\t0.85\t0.10\t0.120\t120",
        "1\trs003\t3000\tA\tG\t1.30\t0.12\t0.020\t120",
    ]) + "\n")
    write_text(root / "meta_study2.tsv", "\n".join([
        "CHR\tSNP\tBP\tA1\tA2\tOR\tSE\tP\tNMISS",
        "1\trs001\t1000\tG\tA\t1.10\t0.11\t0.060\t118",
        "1\trs002\t2000\tT\tC\t0.80\t0.12\t0.090\t118",
        "1\trs003\t3000\tA\tG\t1.25\t0.13\t0.030\t118",
    ]) + "\n")
    write_text(root / "plink_assoc_template.tsv", "\n".join([
        "CHR\tSNP\tBP\tA1\tF_A\tF_U\tA2\tCHISQ\tP\tOR",
        "1\trs001\t1000\tG\t0.60\t0.20\tA\t4.20\t0.040\t1.80",
        "1\trs002\t2000\tT\t0.30\t0.50\tC\t2.40\t0.121\t0.70",
        "1\trs003\t3000\tA\t0.70\t0.25\tG\t5.10\t0.024\t2.10",
        "1\trs004\t4000\tC\t0.55\t0.35\tT\t3.80\t0.051\t1.50",
    ]) + "\n")
    write_text(root / "gcta_cojo.tsv", "\n".join([
        "SNP\tA1\tA2\tfreq\tb\tse\tp\tN",
        "rs001\tG\tA\t0.40\t0.10\t0.05\t0.040\t120",
        "rs002\tT\tC\t0.35\t-0.08\t0.05\t0.080\t120",
        "rs003\tA\tG\t0.45\t0.16\t0.05\t0.002\t120",
        "rs004\tC\tT\t0.25\t0.05\t0.05\t0.300\t120",
    ]) + "\n")


def write_dosage_file(root: Path) -> None:
    header = ["SNP", "A1", "A2"]
    for family_id, sample, _father, _mother, _sex, _phenotype in STUDY_SAMPLE_METADATA:
        header.extend([family_id, sample])

    dosage_rows = ["\t".join(header)]
    dosage_cycle = [0.00, 1.00, 2.00, 1.00]
    for variant_index, (_chrom, _pos, var_id, ref, alt) in enumerate(PLINK_VARIANTS):
        row = [var_id, alt, ref]
        for sample_index, _sample in enumerate(STUDY_SAMPLES):
            dosage = dosage_cycle[(variant_index + sample_index) % len(dosage_cycle)]
            if dosage >= 1.5:
                row.extend(["1.00", "0.00"])
            elif dosage >= 0.5:
                row.extend(["0.00", "1.00"])
            else:
                row.extend(["0.00", "0.00"])
        dosage_rows.append("\t".join(row))
    write_text(root / "plink_dosage.dosage", "\n".join(dosage_rows) + "\n")


def write_flare_files(root: Path) -> None:
    write_vcf(root / "flare.ref.vcf", REF_SAMPLES, reference=True, variants=FLARE_VARIANTS)
    write_vcf(root / "flare.gt.vcf", ["ADM001", "ADM002"], reference=False, variants=FLARE_VARIANTS)
    panel = "\n".join(f"{sample}\t{'EUR' if sample.startswith('EUR') else 'AFR'}" for sample in REF_SAMPLES) + "\n"
    write_text(root / "flare.ref.panel.txt", panel)
    map_lines = [f"1\t{var_id}\t{idx * 0.1:.4f}\t{pos}" for idx, (_chrom, pos, var_id, _ref, _alt) in enumerate(FLARE_VARIANTS)]
    write_text(root / "genetic.map", "\n".join(map_lines) + "\n")


def write_plink_vcfs(root: Path) -> None:
    write_vcf(root / "study_plink.vcf", STUDY_SAMPLES, reference=False, variants=PLINK_VARIANTS)
    write_vcf(root / "study_partner.vcf", STUDY_SAMPLES, reference=False, variants=PARTNER_VARIANTS, pattern_offset=1)
    write_vcf(root / "study_diff.vcf", STUDY_SAMPLES, reference=False, variants=PLINK_VARIANTS, pattern_offset=2)


def write_association_files(root: Path) -> None:
    pheno_rows = ["FID\tIID\tTRAIT\tCASECTRL"]
    for sample_idx, sample in enumerate(STUDY_SAMPLES, start=1):
        family_id, *_rest = STUDY_METADATA_BY_SAMPLE[sample]
        trait = 1.1 + (sample_idx * 0.21) + (0.35 if sample_idx % 3 == 0 else 0)
        case_control = 2 if sample_idx % 2 == 0 else 1
        pheno_rows.append(f"{family_id}\t{sample}\t{trait:.2f}\t{case_control}")
    write_text(root / "gwas_pheno.tsv", "\n".join(pheno_rows) + "\n")
    covar_rows = ["FID\tIID\tAGE\tPC1"]
    for sample_idx, sample in enumerate(STUDY_SAMPLES, start=1):
        family_id, *_rest = STUDY_METADATA_BY_SAMPLE[sample]
        age = 35 + (sample_idx * 3)
        pc1 = ((sample_idx % 5) - 2) / 100
        covar_rows.append(f"{family_id}\t{sample}\t{age}\t{pc1:.2f}")
    write_text(root / "gwas_covar.tsv", "\n".join(covar_rows) + "\n")

    twas_gwas_rows = [
        "SNP\tA1\tA2\tBETA\tSE\tP\tZSCORE\tCHR\tBP",
        "rs001\tG\tA\t0.20\t0.10\t0.0455\t2.0\t1\t1000",
        "rs002\tT\tC\t-0.15\t0.10\t0.1336\t-1.5\t1\t2000",
        "rs003\tA\tG\t0.12\t0.10\t0.2301\t1.2\t1\t3000",
        "rs004\tC\tT\t0.05\t0.10\t0.6171\t0.5\t1\t4000",
    ]
    write_text(root / "twas_gwas_summary.tsv", "\n".join(twas_gwas_rows) + "\n")
    write_text(
        root / "twas_covariance.txt",
        "\n".join(
            [
                "GENE RSID1 RSID2 VALUE",
                "GENE1 rs001 rs001 1.0",
                "GENE1 rs001 rs002 0.1",
                "GENE1 rs002 rs002 1.0",
                "GENE2 rs003 rs003 1.0",
                "GENE2 rs003 rs004 0.05",
                "GENE2 rs004 rs004 1.0",
            ]
        )
        + "\n",
    )
    write_text(
        root / "twas_gene_annotation.tsv",
        "\n".join(["gene\tgene_name\tCHR\tP0", "GENE1\tGene One\t1\t1000", "GENE2\tGene Two\t1\t3000"]) + "\n",
    )

    db_path = root / "twas_model.db"
    if db_path.exists():
        db_path.unlink()
    connection = sqlite3.connect(db_path)
    cursor = connection.cursor()
    cursor.execute("CREATE TABLE extra (gene TEXT, genename TEXT, `n.snps.in.model` INTEGER, `pred.perf.R2` DOUBLE, `pred.perf.pval` DOUBLE, `pred.perf.qval` DOUBLE)")
    cursor.execute("CREATE TABLE weights (rsid TEXT, gene TEXT, weight DOUBLE, ref_allele CHARACTER, eff_allele CHARACTER)")
    cursor.executemany(
        "INSERT INTO extra VALUES (?,?,?,?,?,?)",
        [("GENE1", "Gene One", 2, 0.20, 0.01, 0.02), ("GENE2", "Gene Two", 2, 0.15, 0.02, 0.04)],
    )
    cursor.executemany(
        "INSERT INTO weights VALUES (?,?,?,?,?)",
        [("rs001", "GENE1", 0.6, "A", "G"), ("rs002", "GENE1", -0.4, "C", "T"), ("rs003", "GENE2", 0.5, "G", "A"), ("rs004", "GENE2", 0.3, "T", "C")],
    )
    cursor.execute("CREATE INDEX extra_gene ON extra (gene)")
    cursor.execute("CREATE INDEX weights_gene ON weights (gene)")
    cursor.execute("CREATE INDEX weights_rsid ON weights (rsid)")
    connection.commit()
    connection.close()


def write_dna_pipeline_files(root: Path) -> None:
    reference_sequence = (
        "ACGTTGCATGTCAGTACCGATGCTAGCTTGACTGACCTAGGCTTACGATCGTACGGTACCTGACTGATCGTAGCTAGGCTAACGTTGCATTGACCGTACGATGCTAGCATCGATCGTTACGGCATGATCGTAGCTTACGATCGATGCTAGTTGACCGATGCTAGCATGCTAGCATCGTAGGCTAACCGTTAGCATGCTAGGATCCGATGCTTACGATCGTACCGATGCTAGCATCGATGCTAGTTACCGATGCTAGCATCGATGCTA"
    )
    write_text(root / "dna_reference.fa", f">chrSynthetic\n{reference_sequence}\n")

    variant_position = 181
    reference_base = reference_sequence[variant_position - 1]
    alt_base = {"A": "T", "C": "A", "G": "C", "T": "G"}[reference_base]
    read_length = 80
    read_starts = [120, 124, 128, 132, 136, 140, 144, 148, 152, 156, 160, 164]
    reads: list[tuple[str, str]] = []
    for index, start in enumerate(read_starts, start=1):
        sequence = list(reference_sequence[start - 1 : start - 1 + read_length])
        if start <= variant_position <= start + read_length - 1:
            sequence[variant_position - start] = alt_base
        reads.append((f"dna_read_{index:02d}", "".join(sequence)))
    write_fastq(root / "dna_reads.fastq.gz", reads)


def transcript_reads(transcript_name: str, sequence: str, count: int, read_length: int, offset_step: int = 7) -> list[tuple[str, str]]:
    reads = []
    max_start = max(1, len(sequence) - read_length + 1)
    for index in range(count):
        start = (index * offset_step) % max_start
        read_sequence = sequence[start : start + read_length]
        reads.append((f"{transcript_name}_read_{index + 1:03d}", read_sequence))
    return reads


def write_rnaseq_files(root: Path) -> None:
    transcripts = {
        "TXA1": "ATGGCTAACGTAGCTAGCTTACGATCGTACCGATGCTAGCATCGATGCTAGTTCGATCGATGCTAGCATCGTTAGGCTAACGTTAGCATGCTAGCATCGATGCTAGTTCGATCGATGCTAGCATCGATCGTAGCTA",
        "TXB1": "TTACCGATGGTACGATCGTAGCTAACCGATGCTAGGCTAACCATGCTAGTCGATCGTTACCGATGCTAGCATCGATGCTAACGATCGTAGCTAACGGTACCATCGATGCTAGCATCGTAGGCTAACGATCGTAGCTA",
        "TXC1": "GGCATCGTAGCTAACGTTACCGATGCTAGCATCGATCGTAGGCTAACCGATGCTAGCATCGTTAGCATCGATGCTAACCGTAGCTAGCATCGATCGTTACGATGCTAGCATCGATGCTAACCGTAGCTAGCATCGAT",
    }
    transcriptome_lines = []
    for transcript_id, sequence in transcripts.items():
        transcriptome_lines.append(f">{transcript_id}")
        transcriptome_lines.append(sequence)
    write_text(root / "rnaseq_transcriptome.fa", "\n".join(transcriptome_lines) + "\n")
    write_text(root / "rnaseq_tx2gene.tsv", "\n".join(["transcript_id\tgene_id", "TXA1\tGENEA", "TXB1\tGENEB", "TXC1\tGENEC"]) + "\n")

    sample_specs = [
        ("CTRL_1", "control", {"TXA1": 18, "TXB1": 3, "TXC1": 7}),
        ("CTRL_2", "control", {"TXA1": 16, "TXB1": 4, "TXC1": 8}),
        ("TREAT_1", "treatment", {"TXA1": 4, "TXB1": 18, "TXC1": 7}),
        ("TREAT_2", "treatment", {"TXA1": 5, "TXB1": 17, "TXC1": 8}),
    ]
    reads_dir = root / "rnaseq_reads"
    archive_path = root / "rnaseq_reads.zip"
    sample_sheet_rows = ["sample_id\tcondition\tread1"]
    for sample_id, condition, transcript_counts in sample_specs:
        sample_reads: list[tuple[str, str]] = []
        for transcript_id, count in transcript_counts.items():
            sample_reads.extend(transcript_reads(f"{sample_id}_{transcript_id}", transcripts[transcript_id], count, 50))
        fastq_name = f"{sample_id}.fastq.gz"
        write_fastq(reads_dir / fastq_name, sample_reads)
        sample_sheet_rows.append(f"{sample_id}\t{condition}\t{fastq_name}")
    write_text(root / "rnaseq_sample_sheet.tsv", "\n".join(sample_sheet_rows) + "\n")
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for fastq_path in sorted(reads_dir.glob("*.fastq.gz")):
            archive.write(fastq_path, arcname=fastq_path.name)


def run_command(argv: list[str], cwd: Path) -> None:
    result = subprocess.run(argv, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(argv)}\n{result.stdout}")


def executable(path: str | None, fallback: str) -> str:
    if path:
        return path
    found = shutil.which(fallback)
    return found or fallback


def rewrite_psam_with_metadata(path: Path) -> None:
    rows = ["#FID\tIID\tSEX\tPHENO1\tQT\tGROUP\tAGE\tPC1"]
    for idx, (family_id, sample, _father, _mother, sex, phenotype) in enumerate(STUDY_SAMPLE_METADATA, start=1):
        trait = 1.10 + (idx * 0.21) + (0.35 if idx % 3 == 0 else 0)
        group = "case" if phenotype == "2" else "control"
        age = 35 + (idx * 3)
        pc1 = ((idx % 5) - 2) / 100
        rows.append(f"{family_id}\t{sample}\t{sex}\t{phenotype}\t{trait:.2f}\t{group}\t{age}\t{pc1:.2f}")
    write_text(path, "\n".join(rows) + "\n")


def generate_binary_files(root: Path, plink: str, plink2: str) -> None:
    ped_prefix = root / "plink_source"
    run_command([plink, "--file", str(ped_prefix), "--make-bed", "--out", str(root / "plink19_test")], cwd=root)
    run_command([plink, "--vcf", str(root / "study_partner.vcf"), "--make-bed", "--out", str(root / "merge_partner")], cwd=root)

    run_command([plink2, "--bfile", str(root / "plink19_test"), "--make-pgen", "--out", str(root / "plink2_test")], cwd=root)
    rewrite_psam_with_metadata(root / "plink2_test.psam")
    run_command([plink2, "--vcf", str(root / "study_partner.vcf"), "--make-pgen", "--out", str(root / "pmerge_partner")], cwd=root)
    rewrite_psam_with_metadata(root / "pmerge_partner.psam")
    run_command(
        [
            plink2,
            "--vcf",
            str(root / "study_diff.vcf"),
            "--psam",
            str(root / "plink2_test.psam"),
            "--split-par",
            "hg38",
            "--make-pgen",
            "--out",
            str(root / "pdiff_partner"),
        ],
        cwd=root,
    )
    rewrite_psam_with_metadata(root / "pdiff_partner.psam")
    run_command([plink2, "--pfile", str(root / "plink2_test"), "--set-all-var-ids", "@:#:$r:$a", "--make-pgen", "--out", str(root / "plink2_reid")], cwd=root)
    run_command([plink2, "--pfile", str(root / "plink2_test"), "--freq", "--out", str(root / "plink2_read_freq")], cwd=root)

    merge_partner = root / "merge_partner"
    write_text(root / "merge_list.txt", f"{merge_partner}.bed {merge_partner}.bim {merge_partner}.fam\n")
    write_text(root / "pmerge_list.txt", f"{root / 'pmerge_partner'}\n")
    write_text(root / "score_list.txt", f"{root / 'plink2_score.tsv'}\n{root / 'plink2_score_alt.tsv'}\n")
    write_text(root / "meta_list.txt", f"{root / 'meta_study1.tsv'} {root / 'meta_study2.tsv'}\n")


def write_plink2_glm_fixture(root: Path, plink2: str) -> None:
    glm_prefix = root / "plink2_glm_fixture"
    run_command(
        [
            plink2,
            "--pfile",
            str(root / "plink2_test"),
            "--pheno",
            str(root / "plink_pheno.tsv"),
            "--pheno-name",
            "TRAIT",
            "--covar",
            str(root / "plink_covar.tsv"),
            "--covar-name",
            "AGE,PC1",
            "--covar-variance-standardize",
            "--glm",
            "hide-covar",
            "--out",
            str(glm_prefix),
        ],
        cwd=root,
    )
    shutil.copyfile(glm_prefix.with_name(f"{glm_prefix.name}.TRAIT.glm.linear"), root / "plink2_glm_template.tsv")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="validation_artifacts/fixtures")
    parser.add_argument("--plink", default=os.getenv("PLINK19_BIN"))
    parser.add_argument("--plink2", default=os.getenv("PLINK20_BIN"))
    parser.add_argument("--skip-binary-generation", action="store_true")
    args = parser.parse_args()

    root = Path(args.out).resolve()
    root.mkdir(parents=True, exist_ok=True)
    write_vcf(root / "study.vcf", STUDY_SAMPLES, variants=FLARE_VARIANTS)
    write_plink_vcfs(root)
    write_ped_map(root / "plink_source", variants=PLINK_VARIANTS)
    write_flare_files(root)
    write_association_files(root)
    write_support_tables(root)
    write_dosage_file(root)
    write_dna_pipeline_files(root)
    write_rnaseq_files(root)

    if not args.skip_binary_generation:
        plink_bin = executable(args.plink, "plink")
        plink2_bin = executable(args.plink2, "plink2")
        generate_binary_files(root, plink_bin, plink2_bin)
        write_plink2_glm_fixture(root, plink2_bin)

    print(f"Validation fixtures written to {root}")


if __name__ == "__main__":
    main()
