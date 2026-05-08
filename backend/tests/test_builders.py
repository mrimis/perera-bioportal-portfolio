from __future__ import annotations

import os
from types import SimpleNamespace

import django

from tools.builders import build_command
from tools.registry import registry

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bioportal.settings")
django.setup()


class FakeUpload:
    def __init__(self, path):
        self.absolute_path = path
        self.original_name = path.name


def write_fixture(path, content="fixture\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def build(tool_key, function_key, input_group, uploads, parameters, tmp_path):
    tool = registry.get_tool(tool_key)
    function = registry.get_function(tool_key, function_key)
    job = SimpleNamespace(input_group=input_group, parameters=parameters)
    upload_map = {key: FakeUpload(path) for key, path in uploads.items()}
    return build_command(tool, function, job, upload_map, tmp_path / "work", tmp_path / "out")


def test_plink19_dosage_command_includes_fam_and_map(tmp_path):
    dosage = write_fixture(tmp_path / "fixtures" / "plink_dosage.dosage", "SNP A1 A2 FAM001 ADM001\nrs001 G A 0.25\n")
    fam = write_fixture(tmp_path / "fixtures" / "plink19_test.fam", "FAM001 ADM001 0 0 1 1\n")
    map_file = write_fixture(tmp_path / "fixtures" / "plink_source.map", "1 rs001 0 1000\n")

    built = build(
        "plink19",
        "dosage",
        "dosage",
        {"dosage": dosage, "fam": fam, "map": map_file},
        {},
        tmp_path,
    )

    assert "--dosage" in built.argv
    assert "--fam" in built.argv
    assert "--map" in built.argv


def test_plink19_gene_report_uses_two_positional_inputs(tmp_path):
    bed = write_fixture(tmp_path / "fixtures" / "input.bed")
    bim = write_fixture(tmp_path / "fixtures" / "input.bim")
    fam = write_fixture(tmp_path / "fixtures" / "input.fam")
    report = write_fixture(tmp_path / "fixtures" / "assoc.tsv", "CHR\tSNP\tBP\tP\n1\trs001\t1000\t0.01\n")
    gene_list = write_fixture(tmp_path / "fixtures" / "genes.txt", "GENE1\t1\t900\t1500\n")

    built = build(
        "plink19",
        "gene-report",
        "plink_bfile",
        {"bed": bed, "bim": bim, "fam": fam, "gene_report": report, "gene_list": gene_list},
        {},
        tmp_path,
    )

    argv = [str(part) for part in built.argv]
    assert "--gene-report" in argv
    assert "--gene-list" not in argv
    gene_index = argv.index("--gene-report")
    assert argv[gene_index + 1].endswith("gene_report.tsv")
    assert argv[gene_index + 2].endswith("gene_list.txt")


def test_plink19_meta_analysis_expands_list_file_contents(tmp_path):
    meta_list = write_fixture(
        tmp_path / "fixtures" / "meta_list.txt",
        "/data/validation/fixtures/meta_study1.tsv /data/validation/fixtures/meta_study2.tsv\n",
    )

    built = build(
        "plink19",
        "meta-analysis",
        "meta_files",
        {"meta_list": meta_list},
        {},
        tmp_path,
    )

    argv = [str(part) for part in built.argv]
    meta_index = argv.index("--meta-analysis")
    assert argv[meta_index + 1] == "/data/validation/fixtures/meta_study1.tsv"
    assert argv[meta_index + 2] == "/data/validation/fixtures/meta_study2.tsv"


def test_plink20_pgen_diff_uses_full_comparison_fileset(tmp_path):
    uploads = {
        "pgen": write_fixture(tmp_path / "fixtures" / "primary.pgen"),
        "pvar": write_fixture(tmp_path / "fixtures" / "primary.pvar"),
        "psam": write_fixture(tmp_path / "fixtures" / "primary.psam"),
        "other_pgen": write_fixture(tmp_path / "fixtures" / "other.pgen"),
        "other_pvar": write_fixture(tmp_path / "fixtures" / "other.pvar"),
        "other_psam": write_fixture(tmp_path / "fixtures" / "other.psam"),
    }

    built = build("plink20", "pgen-diff", "pgen_diff", uploads, {}, tmp_path)

    argv = [str(part) for part in built.argv]
    diff_index = argv.index("--pgen-diff")
    assert argv[diff_index + 1].endswith("comparison_input.pgen")
    assert argv[diff_index + 2].endswith("comparison_input.pvar")
    assert argv[diff_index + 3].endswith("comparison_input.psam")


def test_plink_special_cases_cover_ld_pair_and_gwas_ssf(tmp_path):
    pgen = write_fixture(tmp_path / "fixtures" / "input.pgen")
    pvar = write_fixture(tmp_path / "fixtures" / "input.pvar")
    psam = write_fixture(tmp_path / "fixtures" / "input.psam")
    assoc = write_fixture(tmp_path / "fixtures" / "assoc.glm.linear", "#CHROM\tPOS\tID\tP\n1\t1000\trs001\t0.01\n")

    ld_built = build(
        "plink20",
        "ld",
        "plink2_pfile",
        {"pgen": pgen, "pvar": pvar, "psam": psam},
        {"variant_a": "rs001", "variant_b": "rs002"},
        tmp_path,
    )
    ld_argv = [str(part) for part in ld_built.argv]
    ld_index = ld_argv.index("--ld")
    assert ld_argv[ld_index + 1 : ld_index + 3] == ["rs001", "rs002"]

    ssf_built = build("plink20", "gwas-ssf", "assoc_report", {"assoc_report": assoc}, {}, tmp_path)
    ssf_argv = [str(part) for part in ssf_built.argv]
    ssf_index = ssf_argv.index("--gwas-ssf")
    assert ssf_argv[ssf_index + 1].startswith("file=")
