from tools.registry import registry


def test_registry_exposes_required_tools():
    tool_keys = {tool["key"] for tool in registry.list_tools()}
    assert {"plink19", "plink20", "gcta", "beagle", "flare"}.issubset(tool_keys)


def test_plink_function_schema_contains_upload_hints():
    function = registry.get_function("plink19", "freq")
    assert function["input_groups"]
    assert function["input_groups"][0]["hint"]
    assert any(parameter["key"] == "advanced_flags" for parameter in function["parameters"])


def test_beagle_and_flare_have_multiple_output_patterns():
    beagle = registry.get_function("beagle", "impute")
    flare = registry.get_function("flare", "local-ancestry")
    assert "*.vcf.gz" in beagle["output_patterns"]
    assert "*.anc.vcf.gz" in flare["output_patterns"]


def test_pipeline_functions_expose_workflow_steps():
    variant = registry.get_function("variant", "gatk-variant-pipeline")
    rnaseq = registry.get_function("rnaseq", "salmon-expression-pipeline")
    assert len(variant["workflow_steps"]) >= 6
    assert any("Variant calling" in step["title"] for step in variant["workflow_steps"])
    assert len(rnaseq["workflow_steps"]) >= 8
    assert any("Differential-expression" in step["title"] for step in rnaseq["workflow_steps"])


def test_table_inputs_expose_format_guides():
    association = registry.get_function("association", "gwas-plink2")
    phenotype = next(item for item in association["extra_inputs"] if item["key"] == "pheno")
    assert phenotype["format_guide"]["columns"]
    assert phenotype["format_guide"]["example_lines"]


def test_gcta_functions_are_registered():
    gcta = registry.get_function("gcta", "reml")
    assert gcta["tool_label"] == "GCTA"
    assert any(item["key"] == "pheno" for item in gcta["extra_inputs"])


def test_registry_exposes_parameter_examples_for_beginner_guidance():
    gcta = registry.get_function("gcta", "reml")
    advanced = next(parameter for parameter in gcta["parameters"] if parameter["key"] == "advanced_flags")
    assert advanced["examples"]
    assert any("--keep keep_samples.txt" in example["value"] for example in advanced["examples"])

    rnaseq = registry.get_function("rnaseq", "salmon-expression-pipeline")
    library_type = next(parameter for parameter in rnaseq["parameters"] if parameter["key"] == "library_type")
    assert library_type["examples"]
    assert any(example["value"] == "A" for example in library_type["examples"])
