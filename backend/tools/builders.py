from __future__ import annotations

import os
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

from common.files import safe_filename


class CommandBuildError(ValueError):
    pass


@dataclass
class StagedInput:
    key: str
    path: Path
    original_name: str


@dataclass
class BuiltCommand:
    argv: list[str]
    output_prefix: Path
    output_dir: Path

    @property
    def preview(self) -> str:
        return shlex.join(str(part) for part in self.argv)


def _stage_upload(upload, destination: Path, name: str | None = None) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    safe_name = safe_filename(name or upload.original_name)
    target = destination / safe_name
    source = upload.absolute_path
    if target.exists():
        target.unlink()
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)
    return target


def _compound_suffix(filename: str) -> str:
    lower = filename.lower()
    for suffix in (".grm.N.bin", ".grm.bin", ".grm.id"):
        if lower.endswith(suffix.lower()):
            return suffix.lower()
    for suffix in (".vcf.gz", ".pvar.zst", ".fa.gz", ".fasta.gz", ".fna.gz"):
        if lower.endswith(suffix):
            return suffix
    return Path(filename).suffix


def _staged_input_name(input_key: str, original_name: str) -> str:
    return safe_filename(f"{input_key}{_compound_suffix(original_name)}")


def _selected_input_group(function: dict[str, Any], input_group_key: str) -> dict[str, Any]:
    for group in function.get("input_groups", []):
        if group["key"] == input_group_key:
            return group
    raise CommandBuildError(f"Input group '{input_group_key}' is not valid for {function['label']}.")


def _validate_raw_tokens(raw: str) -> list[str]:
    if not raw:
        return []
    tokens = shlex.split(raw)
    blocked = {";", "&&", "||", "|", ">", ">>", "<", "`", "$("}
    for token in tokens:
        if token in blocked or any(piece in token for piece in ["\x00", "\n", "\r"]):
            raise CommandBuildError("Advanced flags contain shell control characters, which are not allowed.")
        if token.startswith("/") or ".." in Path(token).parts:
            raise CommandBuildError("Advanced flags may not reference absolute paths or parent directories.")
    return tokens


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _replace_arg_after(args: list[str], flag: str, value: Any) -> None:
    try:
        index = args.index(flag)
    except ValueError as exc:
        raise CommandBuildError(f"Cannot replace argument after missing flag {flag}.") from exc
    if len(args) <= index + 1:
        args.append(str(value))
    else:
        args[index + 1] = str(value)


def _append_after(args: list[str], flag: str, value: Any) -> None:
    if value in {"", None, False}:
        return
    try:
        index = args.index(flag)
    except ValueError as exc:
        raise CommandBuildError(f"Cannot append modifier after missing flag {flag}.") from exc
    args.insert(index + 1, str(value))


def _build_input_args(input_group: dict[str, Any], staged: dict[str, StagedInput], tool_key: str) -> list[str]:
    key = input_group["key"]
    if key == "plink_bfile":
        prefix = staged["bed"].path.with_suffix("")
        for suffix, input_key in [(".bed", "bed"), (".bim", "bim"), (".fam", "fam")]:
            desired = prefix.with_suffix(suffix)
            if staged[input_key].path != desired:
                staged[input_key].path.replace(desired)
                staged[input_key].path = desired
        return ["--bfile", str(prefix)]
    if key == "plink2_pfile":
        prefix = staged["pgen"].path.with_suffix("")
        pvar_suffix = ".pvar.zst" if staged["pvar"].path.name.lower().endswith(".pvar.zst") else ".pvar"
        desired_paths = {
            "pgen": prefix.with_suffix(".pgen"),
            "pvar": Path(f"{prefix}{pvar_suffix}"),
            "psam": prefix.with_suffix(".psam"),
        }
        for input_key, desired in desired_paths.items():
            if staged[input_key].path != desired:
                staged[input_key].path.replace(desired)
                staged[input_key].path = desired
        args = ["--pfile", str(prefix)]
        if pvar_suffix == ".pvar.zst":
            args.append("vzs")
        return args
    if key == "plink_pedmap":
        return ["--ped", str(staged["ped"].path), "--map", str(staged["map"].path)]
    if key == "gcta_grm":
        prefix = staged["grm_bin"].path.parent / "input_grm"
        desired_paths = {
            "grm_bin": Path(f"{prefix}.grm.bin"),
            "grm_nbin": Path(f"{prefix}.grm.N.bin"),
            "grm_id": Path(f"{prefix}.grm.id"),
        }
        for input_key, desired in desired_paths.items():
            if staged[input_key].path != desired:
                staged[input_key].path.replace(desired)
                staged[input_key].path = desired
        return ["--grm", str(prefix)]
    if key == "vcf":
        path = staged["vcf"].path
        if path.suffix.lower() == ".bcf":
            return ["--bcf", str(path)]
        return ["--vcf", str(path)]
    if key == "dosage":
        args = ["--dosage", str(staged["dosage"].path), "--fam", str(staged["fam"].path)]
        if "map" in staged:
            args.extend(["--map", str(staged["map"].path)])
        return args
    if key == "pgen_diff":
        primary_prefix = staged["pgen"].path.with_suffix("")
        primary_pvar_suffix = ".pvar.zst" if staged["pvar"].path.name.lower().endswith(".pvar.zst") else ".pvar"
        primary_desired_paths = {
            "pgen": primary_prefix.with_suffix(".pgen"),
            "pvar": Path(f"{primary_prefix}{primary_pvar_suffix}"),
            "psam": primary_prefix.with_suffix(".psam"),
        }
        for input_key, desired in primary_desired_paths.items():
            if staged[input_key].path != desired:
                staged[input_key].path.replace(desired)
                staged[input_key].path = desired

        other_prefix = staged["other_pgen"].path.parent / "comparison_input"
        other_pvar_suffix = ".pvar.zst" if staged["other_pvar"].path.name.lower().endswith(".pvar.zst") else ".pvar"
        other_desired_paths = {
            "other_pgen": other_prefix.with_suffix(".pgen"),
            "other_pvar": Path(f"{other_prefix}{other_pvar_suffix}"),
            "other_psam": other_prefix.with_suffix(".psam"),
        }
        for input_key, desired in other_desired_paths.items():
            if staged[input_key].path != desired:
                staged[input_key].path.replace(desired)
                staged[input_key].path = desired

        args = ["--pfile", str(primary_prefix)]
        if primary_pvar_suffix == ".pvar.zst":
            args.append("vzs")
        args.extend(["--pgen-diff", str(staged["other_pgen"].path), str(staged["other_pvar"].path), str(staged["other_psam"].path)])
        return args
    if key in {"report", "meta_files", "pmerge_list", "assoc_report"}:
        return []
    if tool_key in {"beagle", "flare"}:
        return []
    raise CommandBuildError(f"Unsupported input group '{key}'.")


def _parameter_args(function: dict[str, Any], parameters: dict[str, Any], staged: dict[str, StagedInput], args: list[str]) -> list[str]:
    generated: list[str] = []
    for spec in function.get("parameters", []):
        key = spec["key"]
        value = parameters.get(key, spec.get("default", ""))
        if spec.get("required") and value in {"", None}:
            raise CommandBuildError(f"Missing required parameter: {key}")
        if spec["type"] in {"raw_flags", "raw_kv"}:
            if key == "advanced_flags" and function.get("key") in {"adjust-file", "sample-diff"}:
                continue
            if key == "advanced_flags" and getattr(settings, "ALLOW_ADVANCED_TOOL_ARGS", False):
                generated.extend(_validate_raw_tokens(value or ""))
            continue
        if "replace_arg_after" in spec and value not in {"", None}:
            _replace_arg_after(args, spec["replace_arg_after"], value)
            continue
        if "append_after" in spec:
            literal = spec.get("literal")
            _append_after(args, spec["append_after"], literal if literal is not None and _coerce_bool(value) else value)
            continue
        if spec.get("type") == "input_as_flag":
            input_key = spec["input_key"]
            if input_key not in staged:
                raise CommandBuildError(f"Input parameter {input_key} was not staged.")
            generated.extend([spec["flag"], str(staged[input_key].path)])
            continue
        flag = spec.get("flag")
        if not flag or value in {"", None, False}:
            continue
        if spec.get("type") == "boolean":
            if _coerce_bool(value):
                generated.append(flag)
        else:
            generated.extend([flag, str(value)])
    return generated


def _extra_input_args(function: dict[str, Any], staged: dict[str, StagedInput]) -> list[str]:
    args: list[str] = []
    for spec in function.get("extra_inputs", []):
        if spec["key"] not in staged:
            if spec.get("required"):
                raise CommandBuildError(f"Missing required input file: {spec['key']}")
            continue
        if "flag" in spec:
            args.extend([spec["flag"], str(staged[spec["key"]].path)])
    return args


def _stage_function_inputs(function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path) -> tuple[dict[str, Any], dict[str, StagedInput]]:
    input_group = _selected_input_group(function, job.input_group)
    stage_dir = work_dir / "inputs"
    staged: dict[str, StagedInput] = {}
    for file_spec in input_group.get("files", []):
        upload = upload_map.get(file_spec["key"])
        if not upload and file_spec.get("required"):
            raise CommandBuildError(f"Missing required input file: {file_spec['key']}")
        if upload:
            path = _stage_upload(upload, stage_dir, _staged_input_name(file_spec["key"], upload.original_name))
            staged[file_spec["key"]] = StagedInput(file_spec["key"], path, upload.original_name)
    for input_spec in function.get("extra_inputs", []):
        upload = upload_map.get(input_spec["key"])
        if upload:
            staged[input_spec["key"]] = StagedInput(
                input_spec["key"],
                _stage_upload(upload, stage_dir, _staged_input_name(input_spec["key"], upload.original_name)),
                upload.original_name,
            )
        elif input_spec.get("required"):
            raise CommandBuildError(f"Missing required input file: {input_spec['key']}")
    return input_group, staged


def _parameter_value(function: dict[str, Any], parameters: dict[str, Any], key: str, default: Any = "") -> Any:
    for spec in function.get("parameters", []):
        if spec["key"] == key:
            return parameters.get(key, spec.get("default", default))
    return parameters.get(key, default)


def _optional_cli(args: list[str], flag: str, value: Any) -> None:
    if value not in {"", None, False}:
        args.extend([flag, str(value)])


def _dedupe_kv_args(tokens: list[str]) -> list[str]:
    indexed: dict[str, int] = {}
    deduped: list[str] = []
    for token in tokens:
        if "=" not in token or token.startswith("--"):
            deduped.append(token)
            continue
        key = token.split("=", 1)[0]
        if key in indexed:
            deduped[indexed[key]] = token
        else:
            indexed[key] = len(deduped)
            deduped.append(token)
    return deduped


def _list_file_tokens(path: Path) -> list[str]:
    tokens: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        tokens.extend(shlex.split(stripped))
    return tokens


def _apply_plink_special_cases(function: dict[str, Any], parameters: dict[str, Any], staged: dict[str, StagedInput], args: list[str]) -> None:
    key = function["key"]
    if key == "indep" and "--indep-pairwise" in args:
        index = args.index("--indep-pairwise")
        args[index + 1 : index + 4] = [
            str(parameters.get("window", 50)),
            str(parameters.get("step", 5)),
            str(parameters.get("r2", 0.2)),
        ]
    elif key == "twolocus":
        args.extend([str(parameters.get("variant_a", "")), str(parameters.get("variant_b", ""))])
    elif key == "ld" and function["label"].startswith("Single-pair LD"):
        args.extend([str(parameters.get("variant_a", "")), str(parameters.get("variant_b", ""))])
    elif key == "gene-report":
        args.extend(["--gene-report", str(staged["gene_report"].path), str(staged["gene_list"].path)])
    elif key == "meta-analysis":
        tokens = _list_file_tokens(staged["meta_list"].path)
        if not tokens:
            raise CommandBuildError("Meta-analysis list file is empty.")
        args.extend(["--meta-analysis", *tokens])
    elif key == "gwas-ssf":
        args.extend(["--gwas-ssf", f"file={staged['assoc_report'].path}"])
    elif key == "adjust-file":
        args.extend(["--adjust-file", str(staged["assoc_report"].path)])
        if getattr(settings, "ALLOW_ADVANCED_TOOL_ARGS", False):
            args.extend(_validate_raw_tokens(parameters.get("advanced_flags", "") or ""))
    elif key == "annotate":
        args.extend(["--annotate", str(staged["report"].path)])
        if "attrib" in staged:
            args.append(f"attrib={staged['attrib'].path}")
    elif key == "sample-diff":
        if getattr(settings, "ALLOW_ADVANCED_TOOL_ARGS", False):
            args.extend(_validate_raw_tokens(parameters.get("advanced_flags", "") or ""))
        args.extend([f"base={parameters.get('sample_a', 'ADM001')}", str(parameters.get("sample_b", "ADM002"))])


def build_plink_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    input_group = _selected_input_group(function, job.input_group)
    stage_dir = work_dir / "inputs"
    staged: dict[str, StagedInput] = {}
    for file_spec in input_group.get("files", []):
        upload = upload_map.get(file_spec["key"])
        if not upload and file_spec.get("required"):
            raise CommandBuildError(f"Missing required input file: {file_spec['key']}")
        if upload:
            path = _stage_upload(upload, stage_dir, _staged_input_name(file_spec["key"], upload.original_name))
            staged[file_spec["key"]] = StagedInput(file_spec["key"], path, upload.original_name)
    for input_spec in function.get("extra_inputs", []):
        upload = upload_map.get(input_spec["key"])
        if upload:
            staged[input_spec["key"]] = StagedInput(
                input_spec["key"],
                _stage_upload(upload, stage_dir, _staged_input_name(input_spec["key"], upload.original_name)),
                upload.original_name,
            )
        elif input_spec.get("required"):
            raise CommandBuildError(f"Missing required input file: {input_spec['key']}")

    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    executable = getattr(settings, tool["binary_setting"])
    args = _build_input_args(input_group, staged, tool["key"])
    args.extend(function.get("base_args", []))
    args.extend(_extra_input_args(function, staged))
    parameters = job.parameters or {}
    _apply_plink_special_cases(function, parameters, staged, args)
    args.extend(_parameter_args(function, parameters, staged, args))
    args.extend(["--out", str(output_prefix)])
    return BuiltCommand([executable, *args], output_prefix, output_dir)


def build_gcta_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    input_group, staged = _stage_function_inputs(function, job, upload_map, work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    executable = getattr(settings, tool["binary_setting"])
    args = _build_input_args(input_group, staged, tool["key"])
    args.extend(function.get("base_args", []))
    args.extend(_extra_input_args(function, staged))
    args.extend(_parameter_args(function, job.parameters or {}, staged, args))
    args.extend(["--out", str(output_prefix)])
    return BuiltCommand([executable, *args], output_prefix, output_dir)


def build_java_kv_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    input_group = _selected_input_group(function, job.input_group)
    stage_dir = work_dir / "inputs"
    staged: dict[str, StagedInput] = {}
    for file_spec in input_group.get("files", []):
        upload = upload_map.get(file_spec["key"])
        if not upload and file_spec.get("required"):
            raise CommandBuildError(f"Missing required input file: {file_spec['key']}")
        if upload:
            staged[file_spec["key"]] = StagedInput(
                file_spec["key"],
                _stage_upload(upload, stage_dir, _staged_input_name(file_spec["key"], upload.original_name)),
                upload.original_name,
            )
    for input_spec in function.get("extra_inputs", []):
        upload = upload_map.get(input_spec["key"])
        if upload:
            staged[input_spec["key"]] = StagedInput(
                input_spec["key"],
                _stage_upload(upload, stage_dir, _staged_input_name(input_spec["key"], upload.original_name)),
                upload.original_name,
            )
        elif input_spec.get("required"):
            raise CommandBuildError(f"Missing required input file: {input_spec['key']}")

    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    parameters = job.parameters or {}
    memory_gb = int(parameters.get("java_memory_gb", 8))
    jar_path = getattr(settings, tool["jar_setting"])
    args = [settings.JAVA_BIN, f"-Xmx{memory_gb}g", "-jar", jar_path]

    kv_args = list(function.get("base_args", []))
    for file_spec in input_group.get("files", []):
        if file_spec["key"] in staged:
            kv_args.append(f"{file_spec['key']}={staged[file_spec['key']].path}")
    for input_spec in function.get("extra_inputs", []):
        if input_spec["key"] in staged:
            kv_args.append(f"{input_spec.get('kv_name', input_spec['key'])}={staged[input_spec['key']].path}")
    kv_args.append(f"out={output_prefix}")

    for spec in function.get("parameters", []):
        key = spec["key"]
        if key in {"java_memory_gb", "advanced_flags"}:
            continue
        value = parameters.get(key, spec.get("default", ""))
        if value in {"", None}:
            continue
        if spec.get("type") == "boolean":
            bool_value = _coerce_bool(value)
            if not bool_value and spec.get("default") is not True:
                continue
            value = str(bool_value).lower()
        kv_args.append(f"{key}={value}")

    if getattr(settings, "ALLOW_ADVANCED_TOOL_ARGS", False):
        kv_args.extend(_validate_raw_tokens(parameters.get("advanced_flags", "") or ""))

    return BuiltCommand([*args, *_dedupe_kv_args(kv_args)], output_prefix, output_dir)


def build_association_gwas_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    input_group, staged = _stage_function_inputs(function, job, upload_map, work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    input_cli = _build_input_args(input_group, staged, tool["key"])
    if input_cli[0] == "--pfile":
        input_mode = "pfile"
        input_prefix = input_cli[1]
        vcf = ""
    elif input_cli[0] == "--bfile":
        input_mode = "bfile"
        input_prefix = input_cli[1]
        vcf = ""
    elif input_cli[0] == "--vcf":
        input_mode = "vcf"
        input_prefix = ""
        vcf = input_cli[1]
    else:
        raise CommandBuildError("Association GWAS currently supports PFILE, BFILE, or VCF genotype input.")

    parameters = job.parameters or {}
    args = [
        getattr(settings, "PYTHON_BIN", "python"),
        str(Path(settings.BASE_DIR) / "tools" / "wrappers" / "gwas_plink2.py"),
        "--plink2-bin",
        getattr(settings, "PLINK20_BIN"),
        "--out-prefix",
        str(output_prefix),
        "--input-mode",
        input_mode,
        "--pheno",
        str(staged["pheno"].path),
        "--trait-type",
        str(_parameter_value(function, parameters, "trait_type", "quantitative")),
    ]
    if input_prefix:
        args.extend(["--input-prefix", input_prefix])
    if vcf:
        args.extend(["--vcf", vcf])
    _optional_cli(args, "--pheno-name", _parameter_value(function, parameters, "pheno_name"))
    if "covar" in staged:
        args.extend(["--covar", str(staged["covar"].path)])
        if _coerce_bool(_parameter_value(function, parameters, "covar_variance_standardize", True)):
            args.append("--covar-variance-standardize")
    _optional_cli(args, "--covar-names", _parameter_value(function, parameters, "covar_names"))
    for key, flag in [
        ("maf", "--maf"),
        ("geno", "--geno"),
        ("mind", "--mind"),
        ("threads", "--threads"),
        ("memory_mb", "--memory-mb"),
        ("glm_modifiers", "--glm-modifiers"),
    ]:
        _optional_cli(args, flag, _parameter_value(function, parameters, key))
    return BuiltCommand(args, output_prefix, output_dir)


def build_twas_spredixcan_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    _input_group, staged = _stage_function_inputs(function, job, upload_map, work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    parameters = job.parameters or {}
    args = [
        getattr(settings, "PYTHON_BIN", "python"),
        str(Path(settings.BASE_DIR) / "tools" / "wrappers" / "twas_spredixcan.py"),
        "--python-bin",
        getattr(settings, "PYTHON_BIN", "python"),
        "--metaxcan-software-dir",
        str(getattr(settings, "METAXCAN_SOFTWARE_DIR")),
        "--out-prefix",
        str(output_prefix),
        "--gwas",
        str(staged["gwas"].path),
        "--model-db",
        str(staged["model_db"].path),
        "--covariance",
        str(staged["covariance"].path),
    ]
    if "gene_annotation" in staged:
        args.extend(["--gene-annotation", str(staged["gene_annotation"].path)])
    for key, flag in [
        ("gene_column", "--gene-column"),
        ("annotation_chr_column", "--annotation-chr-column"),
        ("annotation_pos_column", "--annotation-pos-column"),
        ("snp_column", "--snp-column"),
        ("effect_allele_column", "--effect-allele-column"),
        ("non_effect_allele_column", "--non-effect-allele-column"),
        ("beta_column", "--beta-column"),
        ("se_column", "--se-column"),
        ("pvalue_column", "--pvalue-column"),
        ("zscore_column", "--zscore-column"),
        ("gwas_n", "--gwas-n"),
        ("gwas_h2", "--gwas-h2"),
    ]:
        _optional_cli(args, flag, _parameter_value(function, parameters, key))
    if _coerce_bool(_parameter_value(function, parameters, "single_snp_model", False)):
        args.append("--single-snp-model")
    return BuiltCommand(args, output_prefix, output_dir)


def build_fastqc_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    _input_group, staged = _stage_function_inputs(function, job, upload_map, work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    parameters = job.parameters or {}
    args = [
        getattr(settings, "PYTHON_BIN", "python"),
        str(Path(settings.BASE_DIR) / "tools" / "wrappers" / "fastqc_qc.py"),
        "--fastqc-bin",
        getattr(settings, "FASTQC_BIN"),
        "--out-prefix",
        str(output_prefix),
        "--read1",
        str(staged["read1"].path),
    ]
    if "read2" in staged:
        args.extend(["--read2", str(staged["read2"].path)])
    _optional_cli(args, "--threads", _parameter_value(function, parameters, "threads"))
    return BuiltCommand(args, output_prefix, output_dir)


def build_dna_variant_pipeline_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    _input_group, staged = _stage_function_inputs(function, job, upload_map, work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    parameters = job.parameters or {}
    args = [
        getattr(settings, "PYTHON_BIN", "python"),
        str(Path(settings.BASE_DIR) / "tools" / "wrappers" / "dna_variant_pipeline.py"),
        "--fastqc-bin",
        getattr(settings, "FASTQC_BIN"),
        "--fastp-bin",
        getattr(settings, "FASTP_BIN"),
        "--bwa-bin",
        getattr(settings, "BWA_BIN"),
        "--samtools-bin",
        getattr(settings, "SAMTOOLS_BIN"),
        "--gatk-bin",
        getattr(settings, "GATK_BIN"),
        "--out-prefix",
        str(output_prefix),
        "--reference",
        str(staged["reference"].path),
        "--read1",
        str(staged["read1"].path),
    ]
    if "read2" in staged:
        args.extend(["--read2", str(staged["read2"].path)])
    for key, flag in [
        ("sample_name", "--sample-name"),
        ("threads", "--threads"),
        ("java_memory_mb", "--java-memory-mb"),
        ("qualified_quality_phred", "--qualified-quality-phred"),
        ("length_required", "--length-required"),
        ("min_base_quality_score", "--min-base-quality-score"),
        ("call_conf", "--call-conf"),
    ]:
        _optional_cli(args, flag, _parameter_value(function, parameters, key))
    return BuiltCommand(args, output_prefix, output_dir)


def build_rnaseq_pipeline_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    _input_group, staged = _stage_function_inputs(function, job, upload_map, work_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_prefix = output_dir / "result"
    parameters = job.parameters or {}
    args = [
        getattr(settings, "PYTHON_BIN", "python"),
        str(Path(settings.BASE_DIR) / "tools" / "wrappers" / "rnaseq_salmon_pipeline.py"),
        "--fastqc-bin",
        getattr(settings, "FASTQC_BIN"),
        "--fastp-bin",
        getattr(settings, "FASTP_BIN"),
        "--salmon-bin",
        getattr(settings, "SALMON_BIN"),
        "--out-prefix",
        str(output_prefix),
        "--reads-archive",
        str(staged["reads_archive"].path),
        "--sample-sheet",
        str(staged["sample_sheet"].path),
        "--transcriptome",
        str(staged["transcriptome"].path),
        "--tx2gene",
        str(staged["tx2gene"].path),
    ]
    for key, flag in [
        ("threads", "--threads"),
        ("library_type", "--library-type"),
        ("kmer_size", "--kmer-size"),
        ("qualified_quality_phred", "--qualified-quality-phred"),
        ("length_required", "--length-required"),
        ("reference_condition", "--reference-condition"),
        ("contrast_condition", "--contrast-condition"),
        ("min_gene_count", "--min-gene-count"),
    ]:
        _optional_cli(args, flag, _parameter_value(function, parameters, key))
    if _coerce_bool(_parameter_value(function, parameters, "run_differential_expression", True)):
        args.append("--run-differential-expression")
    return BuiltCommand(args, output_prefix, output_dir)


def build_command(tool: dict[str, Any], function: dict[str, Any], job, upload_map: dict[str, Any], work_dir: Path, output_dir: Path) -> BuiltCommand:
    if function["command_style"] == "plink":
        return build_plink_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "gcta":
        return build_gcta_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "java_kv":
        return build_java_kv_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "association_gwas_plink2":
        return build_association_gwas_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "twas_spredixcan":
        return build_twas_spredixcan_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "fastqc_qc":
        return build_fastqc_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "dna_variant_pipeline":
        return build_dna_variant_pipeline_command(tool, function, job, upload_map, work_dir, output_dir)
    if function["command_style"] == "rnaseq_salmon_pipeline":
        return build_rnaseq_pipeline_command(tool, function, job, upload_map, work_dir, output_dir)
    raise CommandBuildError(f"Unsupported command style: {function['command_style']}")
