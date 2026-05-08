from __future__ import annotations

from copy import deepcopy


PLINK_BFILE_GROUP = {
    "key": "plink_bfile",
    "label": "PLINK binary fileset",
    "hint": "Upload the matching .bed, .bim, and .fam files from the same PLINK prefix.",
    "files": [
        {"key": "bed", "label": "BED genotype file", "kind": "plink_bed", "required": True, "extensions": [".bed"]},
        {"key": "bim", "label": "BIM variant file", "kind": "plink_bim", "required": True, "extensions": [".bim"]},
        {"key": "fam", "label": "FAM sample file", "kind": "plink_fam", "required": True, "extensions": [".fam"]},
    ],
}

PLINK_PEDMAP_GROUP = {
    "key": "plink_pedmap",
    "label": "PLINK text PED/MAP fileset",
    "hint": "Upload a .ped pedigree/genotype table with its matching .map variant map.",
    "files": [
        {"key": "ped", "label": "PED genotype file", "kind": "plink_ped", "required": True, "extensions": [".ped"]},
        {"key": "map", "label": "MAP variant file", "kind": "plink_map", "required": True, "extensions": [".map"]},
    ],
}

PLINK_VCF_GROUP = {
    "key": "vcf",
    "label": "VCF/BCF input",
    "hint": "Upload .vcf, .vcf.gz, or .bcf containing genotype calls.",
    "files": [
        {"key": "vcf", "label": "VCF/BCF genotype file", "kind": "vcf_or_bcf", "required": True, "extensions": [".vcf", ".vcf.gz", ".bcf"]},
    ],
}

PLINK2_PFILE_GROUP = {
    "key": "plink2_pfile",
    "label": "PLINK 2 binary PGEN fileset",
    "hint": "Upload the matching .pgen, .pvar/.pvar.zst, and .psam files from the same PLINK 2 prefix.",
    "files": [
        {"key": "pgen", "label": "PGEN genotype file", "kind": "plink2_pgen", "required": True, "extensions": [".pgen"]},
        {"key": "pvar", "label": "PVAR variant file", "kind": "plink2_pvar", "required": True, "extensions": [".pvar", ".pvar.zst"]},
        {"key": "psam", "label": "PSAM sample file", "kind": "plink2_psam", "required": True, "extensions": [".psam"]},
    ],
}

PLINK_DOSAGE_GROUP = {
    "key": "dosage",
    "label": "Dosage association input",
    "hint": "Upload the dosage table together with the matching .fam sample metadata file; add a .map file if you want CHR/BP columns in the output.",
    "files": [
        {"key": "dosage", "label": "Dosage file", "kind": "dosage_table", "required": True, "extensions": [".txt", ".dosage", ".gz"]},
        {"key": "fam", "label": "FAM sample file", "kind": "plink_fam", "required": True, "extensions": [".fam"]},
        {"key": "map", "label": "MAP variant file", "kind": "plink_map", "required": False, "extensions": [".map"]},
    ],
}

PLINK2_PDIFF_GROUP = {
    "key": "pgen_diff",
    "label": "PGEN comparison filesets",
    "hint": "Upload the primary .pgen/.pvar/.psam files together with the comparison fileset to compute sample/variant differences.",
    "files": [
        {"key": "pgen", "label": "Primary PGEN genotype file", "kind": "plink2_pgen", "required": True, "extensions": [".pgen"]},
        {"key": "pvar", "label": "Primary PVAR variant file", "kind": "plink2_pvar", "required": True, "extensions": [".pvar", ".pvar.zst"]},
        {"key": "psam", "label": "Primary PSAM sample file", "kind": "plink2_psam", "required": True, "extensions": [".psam"]},
        {"key": "other_pgen", "label": "Comparison PGEN genotype file", "kind": "plink2_pgen", "required": True, "extensions": [".pgen"]},
        {"key": "other_pvar", "label": "Comparison PVAR variant file", "kind": "plink2_pvar", "required": True, "extensions": [".pvar", ".pvar.zst"]},
        {"key": "other_psam", "label": "Comparison PSAM sample file", "kind": "plink2_psam", "required": True, "extensions": [".psam"]},
    ],
}

PLINK2_READ_FREQ_INPUT = {
    "key": "read_freq",
    "label": "Allele frequency file",
    "kind": "text_table",
    "required": False,
    "flag": "--read-freq",
    "hint": "Optional PLINK 2 .afreq or geno-counts report used to stabilize small-sample frequency estimates.",
}

COMMON_PLINK_PARAMS = [
    {"key": "threads", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "flag": "--threads", "min": 1, "help": "Number of CPU threads for PLINK."},
    {"key": "memory_mb", "label": "Memory (MB)", "type": "integer", "default": 4096, "required": False, "flag": "--memory", "min": 640, "help": "Approximate memory budget in megabytes. PLINK 2 requires at least 640 MB."},
    {"key": "chromosome", "label": "Chromosome filter", "type": "string", "default": "", "required": False, "flag": "--chr", "help": "Optional chromosome/range filter, e.g. 1 or 1-22."},
    {"key": "maf", "label": "Minimum MAF", "type": "float", "default": "", "required": False, "flag": "--maf", "min": 0, "max": 0.5},
    {"key": "geno", "label": "Variant missingness threshold", "type": "float", "default": "", "required": False, "flag": "--geno", "min": 0, "max": 1},
    {"key": "mind", "label": "Sample missingness threshold", "type": "float", "default": "", "required": False, "flag": "--mind", "min": 0, "max": 1},
    {"key": "advanced_flags", "label": "Advanced PLINK flags", "type": "raw_flags", "default": "", "required": False, "help": "Optional expert-only flags. Paths must refer to uploaded files or job-local outputs."},
]


def plink_function(
    *,
    key: str,
    label: str,
    category: str,
    description: str,
    base_args: list[str],
    outputs: list[str],
    input_groups: list[dict] | None = None,
    extra_inputs: list[dict] | None = None,
    params: list[dict] | None = None,
) -> dict:
    return {
        "key": key,
        "label": label,
        "category": category,
        "description": description,
        "command_style": "plink",
        "base_args": base_args,
        "input_groups": deepcopy(input_groups or [PLINK_BFILE_GROUP, PLINK_PEDMAP_GROUP, PLINK_VCF_GROUP]),
        "extra_inputs": extra_inputs or [],
        "parameters": deepcopy(params or COMMON_PLINK_PARAMS),
        "output_patterns": outputs + ["*.log", "*.nosex"],
        "supports_multiple_outputs": True,
        "documentation_hint": "See official PLINK command-line help for full modifier details.",
    }


PLINK19_FUNCTIONS = [
    plink_function(key="make-bed", label="Create binary fileset (--make-bed)", category="Data management", description="Filter and/or convert input data to PLINK 1 binary .bed/.bim/.fam files.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="recode", label="Recode/export data (--recode)", category="Data management", description="Export to PED, A, AD, VCF, 12, transpose, structure, and related PLINK 1 recode formats.", base_args=["--recode"], outputs=["*.ped", "*.map", "*.raw", "*.vcf", "*.tped", "*.tfam"], params=COMMON_PLINK_PARAMS + [{"key": "recode_modifier", "label": "Recode modifier", "type": "string", "default": "vcf", "required": False, "append_after": "--recode", "help": "Examples: vcf, A, AD, 12, transpose, structure."}]),
    plink_function(key="output-chr", label="Chromosome code output (--output-chr)", category="Data management", description="Change chromosome code style while producing a new fileset.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"], params=COMMON_PLINK_PARAMS + [{"key": "output_chr", "label": "Chromosome code style", "type": "choice", "default": "chrM", "choices": ["26", "chr26", "M", "chrM"], "flag": "--output-chr"}]),
    plink_function(key="zero-cluster", label="Zero genotypes by cluster (--zero-cluster)", category="Data management", description="Set genotype calls to missing for specified sample clusters.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"], extra_inputs=[{"key": "within", "label": "Cluster membership file", "kind": "text_table", "required": True, "flag": "--within", "hint": "Sample-to-cluster assignment file."}, {"key": "zero_cluster_map", "label": "Variant-cluster zeroing map", "kind": "text_table", "required": True, "flag": "--zero-cluster", "hint": "Two-column file mapping variant IDs to cluster IDs to zero out."}]),
    plink_function(key="split-x", label="Split pseudoautosomal X (--split-x)", category="Data management", description="Split chrX pseudoautosomal regions before sex-aware analyses.", base_args=["--split-x", "hg38", "no-fail", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="merge-x", label="Merge pseudoautosomal X (--merge-x)", category="Data management", description="Merge chrX pseudoautosomal region back to chrX coding.", base_args=["--merge-x", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="set-me-missing", label="Set Mendel errors missing (--set-me-missing)", category="Data management", description="Set genotypes involved in Mendel errors to missing.", base_args=["--set-me-missing", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="fill-missing-a2", label="Fill missing calls as A2 (--fill-missing-a2)", category="Data management", description="Fill missing calls with homozygous A2 calls for specialized workflows.", base_args=["--fill-missing-a2", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="set-missing-var-ids", label="Set missing variant IDs (--set-missing-var-ids)", category="Data management", description="Replace missing variant IDs using a chromosome/position/allele template.", base_args=["--set-missing-var-ids", "@:#:$1:$2", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="update-map", label="Update variant positions (--update-map)", category="Data management", description="Update base-pair or centimorgan positions from an external mapping file.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"], extra_inputs=[{"key": "update_map", "label": "Update map file", "kind": "text_table", "required": True, "flag": "--update-map", "hint": "Whitespace-delimited variant ID and new position columns."}]),
    plink_function(key="update-ids", label="Update sample IDs (--update-ids)", category="Data management", description="Update FID/IID identifiers from a mapping file.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"], extra_inputs=[{"key": "update_ids", "label": "ID update file", "kind": "text_table", "required": True, "flag": "--update-ids", "hint": "Old FID/IID and new FID/IID columns."}]),
    plink_function(key="flip", label="Flip alleles (--flip)", category="Data management", description="Flip strand coding for a list of variants.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"], extra_inputs=[{"key": "flip_list", "label": "Variant flip list", "kind": "variant_list", "required": True, "flag": "--flip", "hint": "One variant ID per line."}]),
    plink_function(key="flip-scan", label="Allele flip scan (--flip-scan)", category="Data management", description="Scan for strand-flip problems using LD patterns.", base_args=["--flip-scan"], outputs=["*.flipscan"]),
    plink_function(key="keep-allele-order", label="Keep allele order (--keep-allele-order)", category="Data management", description="Preserve input allele ordering while writing a new fileset.", base_args=["--keep-allele-order", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="indiv-sort", label="Sort samples (--indiv-sort)", category="Data management", description="Sort sample order in a new fileset.", base_args=["--indiv-sort", "natural", "--make-bed"], outputs=["*.bed", "*.bim", "*.fam"]),
    plink_function(key="write-covar", label="Write covariate table (--write-covar)", category="Data management", description="Write covariate/phenotype table after filters.", base_args=["--write-covar"], outputs=["*.cov"], extra_inputs=[{"key": "covar", "label": "Covariate file", "kind": "text_table", "required": True, "flag": "--covar", "hint": "Covariate table to pass through after filters."}]),
    plink_function(key="merge", label="Merge filesets (--bmerge/--merge-list)", category="Data management", description="Merge another PLINK 1 fileset or a merge-list into the primary fileset.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam", "*-merge.missnp"], extra_inputs=[{"key": "merge_list", "label": "Merge list", "kind": "text_table", "required": True, "flag": "--merge-list", "hint": "Whitespace-delimited list of BED/BIM/FAM prefixes or explicit file triples."}]),
    plink_function(key="write-snplist", label="Write variant list (--write-snplist)", category="Data management", description="Write IDs of variants remaining after filters.", base_args=["--write-snplist"], outputs=["*.snplist"]),
    plink_function(key="list-duplicate-vars", label="List duplicate variants (--list-duplicate-vars)", category="Data management", description="Report variants with duplicate positions/alleles.", base_args=["--list-duplicate-vars"], outputs=["*.dupvar"]),
    plink_function(key="freq", label="Allele frequencies (--freq/--freqx)", category="Basic statistics", description="Compute allele frequency reports.", base_args=["--freq"], outputs=["*.frq", "*.frqx"], params=COMMON_PLINK_PARAMS + [{"key": "freq_counts", "label": "Use counts modifier", "type": "boolean", "default": False, "append_after": "--freq", "literal": "counts"}]),
    plink_function(key="missing", label="Missingness (--missing)", category="Basic statistics", description="Compute per-sample and per-variant missing genotype reports.", base_args=["--missing"], outputs=["*.imiss", "*.lmiss"]),
    plink_function(key="test-mishap", label="Missing haplotype test (--test-mishap)", category="Basic statistics", description="Test missingness association with flanking haplotypes.", base_args=["--test-mishap"], outputs=["*.missing.hap"]),
    plink_function(key="hardy", label="Hardy-Weinberg test (--hardy)", category="Basic statistics", description="Compute Hardy-Weinberg exact test statistics.", base_args=["--hardy"], outputs=["*.hwe"]),
    plink_function(key="mendel", label="Mendel errors (--mendel)", category="Basic statistics", description="Report Mendel errors across trios/families.", base_args=["--mendel"], outputs=["*.mendel", "*.imendel", "*.fmendel", "*.lmendel"]),
    plink_function(key="het", label="Heterozygosity/Inbreeding (--het/--ibc)", category="Basic statistics", description="Compute heterozygosity and inbreeding coefficient reports.", base_args=["--het"], outputs=["*.het", "*.ibc"]),
    plink_function(key="check-sex", label="Check/impute sex (--check-sex)", category="Basic statistics", description="Compare reported and genotype-inferred sex using X chromosome data.", base_args=["--check-sex"], outputs=["*.sexcheck"]),
    plink_function(key="fst", label="FST estimates (--fst)", category="Basic statistics", description="Estimate fixation index between clusters/populations.", base_args=["--fst"], outputs=["*.fst"], extra_inputs=[{"key": "within", "label": "Population/cluster file", "kind": "text_table", "required": True, "flag": "--within", "hint": "Sample-to-population cluster assignment file."}]),
    plink_function(key="indep", label="LD pruning (--indep/--indep-pairwise)", category="Linkage disequilibrium", description="Generate pruned-in/pruned-out variant lists.", base_args=["--indep-pairwise", "50", "5", "0.2"], outputs=["*.prune.in", "*.prune.out"], params=COMMON_PLINK_PARAMS + [{"key": "window", "label": "Window size", "type": "integer", "default": 50}, {"key": "step", "label": "Step size", "type": "integer", "default": 5}, {"key": "r2", "label": "R2 threshold", "type": "float", "default": 0.2}]),
    plink_function(key="r2", label="LD matrix/report (--r/--r2)", category="Linkage disequilibrium", description="Compute pairwise LD correlations.", base_args=["--r2"], outputs=["*.ld"]),
    plink_function(key="show-tags", label="Tag SNP selection (--show-tags)", category="Linkage disequilibrium", description="Find variants tagged by marker lists under LD thresholds.", base_args=["--show-tags", "all"], outputs=["*.tags.list", "*.tags"], params=COMMON_PLINK_PARAMS + [{"key": "tag_r2", "label": "Tag R2", "type": "float", "default": 0.8, "flag": "--tag-r2"}]),
    plink_function(key="blocks", label="Haplotype blocks (--blocks)", category="Linkage disequilibrium", description="Estimate haplotype block structure.", base_args=["--blocks"], outputs=["*.blocks", "*.blocks.det"]),
    plink_function(key="distance", label="Distance matrices (--distance)", category="Sample distance", description="Compute IBS/Hamming distance matrices.", base_args=["--distance", "square"], outputs=["*.dist", "*.dist.id"]),
    plink_function(key="make-grm-bin", label="Relationship matrix (--make-grm-bin)", category="Relationship/covariance", description="Create GCTA-compatible genomic relationship matrix files.", base_args=["--make-grm-bin"], outputs=["*.grm.bin", "*.grm.N.bin", "*.grm.id"]),
    plink_function(key="rel-cutoff", label="Relatedness pruning (--rel-cutoff)", category="Relationship/covariance", description="Remove one sample from each pair above a relatedness threshold.", base_args=["--rel-cutoff", "0.025"], outputs=["*.rel.id"], params=COMMON_PLINK_PARAMS + [{"key": "cutoff", "label": "Relatedness cutoff", "type": "float", "default": 0.025, "replace_arg_after": "--rel-cutoff"}]),
    plink_function(key="ibs-test", label="Distance phenotype test (--ibs-test)", category="Sample distance", description="Test phenotype association with IBS similarity.", base_args=["--ibs-test"], outputs=["*.ibs.summary", "*.ibs"]),
    plink_function(key="genome", label="Identity-by-descent (--genome)", category="Identity-by-descent", description="Generate pairwise IBD estimates.", base_args=["--genome"], outputs=["*.genome"]),
    plink_function(key="homozyg", label="Runs of homozygosity (--homozyg)", category="Identity-by-descent", description="Detect runs of homozygosity.", base_args=["--homozyg"], outputs=["*.hom", "*.hom.indiv", "*.hom.summary"]),
    plink_function(key="cluster", label="Population clustering (--cluster)", category="Population stratification", description="Cluster samples using pairwise similarity.", base_args=["--cluster"], outputs=["*.cluster1", "*.cluster2", "*.cluster3"]),
    plink_function(key="pca", label="Principal components (--pca)", category="Population stratification", description="Compute principal components from genotype data.", base_args=["--pca", "20"], outputs=["*.eigenvec", "*.eigenval"], params=COMMON_PLINK_PARAMS + [{"key": "components", "label": "Components", "type": "integer", "default": 20, "replace_arg_after": "--pca"}]),
    plink_function(key="mds-plot", label="MDS plot coordinates (--mds-plot)", category="Population stratification", description="Compute multidimensional scaling coordinates.", base_args=["--cluster", "--mds-plot", "4"], outputs=["*.cluster1", "*.cluster2", "*.cluster3", "*.mds"], params=COMMON_PLINK_PARAMS + [{"key": "dimensions", "label": "Dimensions", "type": "integer", "default": 4, "replace_arg_after": "--mds-plot"}]),
    plink_function(key="neighbour", label="Nearest-neighbor analysis (--neighbour)", category="Population stratification", description="Run nearest-neighbor population outlier analysis.", base_args=["--neighbour", "1", "5"], outputs=["*.nearest"]),
    plink_function(key="assoc", label="Basic association (--assoc/--model)", category="Association analysis", description="Run basic case/control or quantitative association tests.", base_args=["--assoc"], outputs=["*.assoc", "*.assoc.logistic", "*.model"]),
    plink_function(key="mh", label="Stratified association (--mh/--mh2/--homog)", category="Association analysis", description="Run Cochran-Mantel-Haenszel and homogeneity tests.", base_args=["--mh"], outputs=["*.cmh", "*.homog"], extra_inputs=[{"key": "within", "label": "Strata/cluster file", "kind": "text_table", "required": True, "flag": "--within", "hint": "Cluster assignment file for stratified tests."}]),
    plink_function(key="gxe", label="GxE quantitative trait (--gxe)", category="Association analysis", description="Test genotype-by-environment interaction for quantitative traits.", base_args=["--gxe"], outputs=["*.qassoc.gxe"], extra_inputs=[{"key": "pheno", "label": "Phenotype file", "kind": "text_table", "required": False, "flag": "--pheno", "hint": "Optional quantitative phenotype table."}, {"key": "covar", "label": "Covariate/environment file", "kind": "text_table", "required": True, "flag": "--covar", "hint": "Covariate table containing the environment variable."}]),
    plink_function(key="linear", label="Linear regression (--linear)", category="Association analysis", description="Run linear regression with optional covariates.", base_args=["--linear"], outputs=["*.assoc.linear"], extra_inputs=[{"key": "pheno", "label": "Phenotype file", "kind": "text_table", "required": False, "flag": "--pheno", "hint": "FID/IID phenotype table."}, {"key": "covar", "label": "Covariate file", "kind": "text_table", "required": False, "flag": "--covar", "hint": "FID/IID covariate table."}]),
    plink_function(key="logistic", label="Logistic regression (--logistic)", category="Association analysis", description="Run logistic regression with optional covariates.", base_args=["--logistic"], outputs=["*.assoc.logistic"], extra_inputs=[{"key": "pheno", "label": "Phenotype file", "kind": "text_table", "required": False, "flag": "--pheno", "hint": "FID/IID phenotype table."}, {"key": "covar", "label": "Covariate file", "kind": "text_table", "required": False, "flag": "--covar", "hint": "FID/IID covariate table."}]),
    plink_function(key="dosage", label="Dosage association (--dosage)", category="Association analysis", description="Run association analysis from dosage-format input.", base_args=[], outputs=["*.assoc.dosage"], input_groups=[PLINK_DOSAGE_GROUP]),
    plink_function(key="lasso", label="LASSO model (--lasso)", category="Association analysis", description="Run LASSO regression.", base_args=["--lasso", "0.5", "0.001"], outputs=["*.lasso"]),
    plink_function(key="test-missing", label="Missingness association (--test-missing)", category="Association analysis", description="Test missingness association with phenotype.", base_args=["--test-missing"], outputs=["*.missing"]),
    plink_function(key="perm", label="Monte Carlo permutation (--mperm)", category="Association analysis", description="Run adaptive/max(T) permutation around association tests.", base_args=["--assoc", "--mperm", "1000"], outputs=["*.assoc", "*.mperm.dump.all", "*.perm"], params=COMMON_PLINK_PARAMS + [{"key": "permutations", "label": "Permutations", "type": "integer", "default": 1000, "replace_arg_after": "--mperm"}]),
    plink_function(key="set-tests", label="Set-based tests (--set-test)", category="Association analysis", description="Run set-based association tests.", base_args=["--assoc", "perm", "--set-test"], outputs=["*.assoc", "*.perm", "*.set"], extra_inputs=[{"key": "set_file", "label": "Set file", "kind": "text_table", "required": True, "flag": "--set", "hint": "Variant set membership file."}]),
    plink_function(key="tdt", label="Transmission disequilibrium (--tdt)", category="Family association", description="Run family-based TDT association tests.", base_args=["--tdt"], outputs=["*.tdt"]),
    plink_function(key="qfam", label="Quantitative family tests (--qfam)", category="Family association", description="Run QFAM permutation-based quantitative family association.", base_args=["--qfam", "perm"], outputs=["*.qfam", "*.perm"], extra_inputs=[{"key": "pheno", "label": "Phenotype file", "kind": "text_table", "required": False, "flag": "--pheno", "hint": "Optional FID/IID phenotype table with a quantitative trait column."}]),
    plink_function(key="annotate", label="Annotate reports (--annotate)", category="Report postprocessing", description="Annotate association reports with variant metadata.", base_args=[], outputs=["*.annot"], input_groups=[{"key": "report", "label": "Association/report file", "hint": "Upload a PLINK association/report file to annotate.", "files": [{"key": "report", "label": "Report file", "kind": "text_table", "required": True, "extensions": [".assoc", ".txt", ".tsv"]}]}], extra_inputs=[{"key": "attrib", "label": "Attribute/range file", "kind": "text_table", "required": False, "hint": "Functional attribute file."}], params=COMMON_PLINK_PARAMS),
    plink_function(key="clump", label="LD clumping (--clump)", category="Report postprocessing", description="Perform LD-based clumping of association results.", base_args=[], outputs=["*.clumped", "*.clumped.best"], extra_inputs=[{"key": "clump_file", "label": "Association result file", "kind": "text_table", "required": True, "flag": "--clump", "hint": "Association report with SNP and P columns."}]),
    plink_function(key="gene-report", label="Gene report (--gene-report)", category="Report postprocessing", description="Create gene-centric reports from association results and ranges.", base_args=[], outputs=["*.genes"], extra_inputs=[{"key": "gene_report", "label": "Association result file", "kind": "text_table", "required": True, "hint": "Association report to summarize by gene."}, {"key": "gene_list", "label": "Gene range list", "kind": "text_table", "required": True, "hint": "Gene range list file with gene name, chromosome, start, and end columns."}]),
    plink_function(key="meta-analysis", label="Meta-analysis (--meta-analysis)", category="Report postprocessing", description="Meta-analyze association summary statistic files.", base_args=[], outputs=["*.meta"], input_groups=[{"key": "meta_files", "label": "Meta-analysis input list", "hint": "Upload a text file listing association summary-stat files available in the job workspace.", "files": [{"key": "meta_list", "label": "Meta-analysis file list", "kind": "text_table", "required": True, "extensions": [".txt", ".list"]}]}]),
    plink_function(key="fast-epistasis", label="Fast epistasis (--fast-epistasis)", category="Epistasis", description="Run fast pairwise epistasis scan.", base_args=["--fast-epistasis"], outputs=["*.epi.cc", "*.epi.qt"]),
    plink_function(key="epistasis", label="Full epistasis (--epistasis)", category="Epistasis", description="Run full pairwise epistasis analysis.", base_args=["--epistasis"], outputs=["*.epi.cc", "*.epi.qt"]),
    plink_function(key="twolocus", label="Two-locus model (--twolocus)", category="Epistasis", description="Evaluate a specified two-locus model.", base_args=["--twolocus"], outputs=["*.twolocus"], params=COMMON_PLINK_PARAMS + [{"key": "variant_a", "label": "Variant A", "type": "string", "default": "", "required": True}, {"key": "variant_b", "label": "Variant B", "type": "string", "default": "", "required": True}]),
    plink_function(key="score", label="Allelic scoring (--score)", category="Scoring", description="Compute allele-score/polygenic-score style sample scores.", base_args=[], outputs=["*.profile"], extra_inputs=[{"key": "score_file", "label": "Score file", "kind": "text_table", "required": True, "flag": "--score", "hint": "Variant/allele/effect-size score file."}]),
]

PLINK2_FUNCTIONS = [
    plink_function(key="make-pgen", label="Create PGEN fileset (--make-pgen)", category="Data management", description="Filter and/or convert input data to PLINK 2 .pgen/.pvar/.psam.", base_args=["--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_PEDMAP_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="make-bed", label="Create PLINK 1 binary (--make-bed)", category="Data management", description="Export PLINK 2 input to .bed/.bim/.fam.", base_args=["--make-bed"], outputs=["*.bed", "*.bim", "*.fam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="export", label="Export formats (--export)", category="Data management", description="Export VCF, BCF, A, AD, ped, haps, bgen, oxford, Av, and related formats.", base_args=["--export", "vcf"], outputs=["*.vcf", "*.vcf.gz", "*.bcf", "*.raw", "*.ped", "*.map", "*.haps", "*.sample", "*.bgen"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], params=COMMON_PLINK_PARAMS + [{"key": "export_format", "label": "Export format", "type": "choice", "default": "vcf", "choices": ["vcf", "vcf-4.2", "bcf", "A", "AD", "ped", "haps", "bgen-1.2", "oxford", "Av"], "replace_arg_after": "--export"}]),
    plink_function(key="output-chr", label="Chromosome code output (--output-chr)", category="Data management", description="Control chromosome-code style in generated output.", base_args=["--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], params=COMMON_PLINK_PARAMS + [{"key": "output_chr", "label": "Chromosome code style", "type": "choice", "default": "chrM", "choices": ["26", "chr26", "M", "chrM"], "flag": "--output-chr"}]),
    plink_function(key="split-par", label="Split PAR (--split-par)", category="Data management", description="Split human X chromosome pseudoautosomal regions.", base_args=["--split-par", "hg38", "--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="merge-par", label="Merge PAR (--merge-par)", category="Data management", description="Merge pseudoautosomal region codes back into chrX.", base_args=["--merge-par", "--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="set-all-var-ids", label="Set variant IDs (--set-all-var-ids)", category="Data management", description="Set all variant IDs from a template.", base_args=["--set-all-var-ids", "@:#:$r:$a", "--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="recover-var-ids", label="Recover variant IDs (--recover-var-ids)", category="Data management", description="Recover original variant IDs after normalization/re-ID workflows.", base_args=["--make-pgen"], outputs=["*.recoverid.dup", "*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "recover_map", "label": "Original variant ID file", "kind": "variant_id_map", "required": True, "flag": "--recover-var-ids", "hint": "Original .pvar, .bim, or VCF/BCF file used to restore IDs."}]),
    plink_function(key="normalize", label="Normalize variants (--normalize)", category="Data management", description="Normalize variant representation using a FASTA reference.", base_args=["--normalize", "--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "fasta", "label": "Reference FASTA", "kind": "fasta", "required": True, "flag": "--fa", "hint": "Reference FASTA file with matching contig names."}]),
    plink_function(key="variance-standardize", label="Variance-standardize (--variance-standardize)", category="Data management", description="Variance-standardize genotype/dosage matrix for downstream analyses.", base_args=["--variance-standardize", "--make-pgen"], outputs=["*.pgen", "*.pvar", "*.psam"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="quantile-normalize", label="Quantile-normalize phenotypes (--quantile-normalize)", category="Data management", description="Apply quantile normalization to phenotype/covariate columns.", base_args=["--quantile-normalize", "--write-covar"], outputs=["*.cov"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="split-cat-pheno", label="Split categorical phenotype (--split-cat-pheno)", category="Data management", description="Convert categorical phenotypes to indicator covariates.", base_args=["--split-cat-pheno", "--write-covar"], outputs=["*.cov"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="pheno-svd", label="Phenotype SVD (--pheno-svd)", category="Data management", description="Compute SVD-based phenotype summaries.", base_args=["--pheno-svd", "2"], outputs=["*.svd.pheno", "*.svd.pheno_wts"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="pmerge", label="Merge PGEN filesets (--pmerge-list)", category="Data management", description="Merge multiple PLINK 2 filesets.", base_args=[], outputs=["*.pgen", "*.pvar", "*.psam", "*.pmerge.missnp"], input_groups=[PLINK2_PFILE_GROUP], extra_inputs=[{"key": "pmerge_list", "label": "Additional filesets list", "kind": "text_table", "required": True, "hint": "Text file listing one additional PLINK 2 fileset prefix per line to merge with the uploaded primary PGEN set."}], params=COMMON_PLINK_PARAMS + [{"key": "pmerge_input", "label": "Pmerge list input", "type": "input_as_flag", "input_key": "pmerge_list", "flag": "--pmerge-list"}]),
    plink_function(key="write-samples", label="Write sample IDs (--write-samples)", category="Data management", description="Write remaining sample IDs after filters.", base_args=["--write-samples"], outputs=["*.id"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="freq", label="Allele frequencies (--freq)", category="Basic statistics", description="Compute allele frequency/count reports.", base_args=["--freq"], outputs=["*.afreq", "*.acount"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="geno-counts", label="Genotype counts (--geno-counts)", category="Basic statistics", description="Report per-variant genotype counts.", base_args=["--geno-counts"], outputs=["*.gcount"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="sample-counts", label="Sample genotype counts (--sample-counts)", category="Basic statistics", description="Report per-sample genotype counts.", base_args=["--sample-counts"], outputs=["*.scount"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="missing", label="Missingness (--missing)", category="Basic statistics", description="Compute sample and variant missingness.", base_args=["--missing"], outputs=["*.smiss", "*.vmiss"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="genotyping-rate", label="Genotyping rate (--genotyping-rate)", category="Basic statistics", description="Report overall genotyping rate.", base_args=["--genotyping-rate"], outputs=["*.genotyping_rate"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="hardy", label="Hardy-Weinberg (--hardy)", category="Basic statistics", description="Compute Hardy-Weinberg exact tests.", base_args=["--hardy"], outputs=["*.hardy"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="het", label="Heterozygosity (--het)", category="Basic statistics", description="Compute heterozygosity/inbreeding report.", base_args=["--het"], outputs=["*.het"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[deepcopy(PLINK2_READ_FREQ_INPUT)]),
    plink_function(key="check-sex", label="Check/impute sex (--check-sex)", category="Basic statistics", description="Check or impute sample sex from genotypes.", base_args=["--check-sex"], outputs=["*.sexcheck"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[deepcopy(PLINK2_READ_FREQ_INPUT)]),
    plink_function(key="fst", label="FST estimates (--fst)", category="Basic statistics", description="Estimate population-pair FST.", base_args=["--fst", "GROUP"], outputs=["*.fst.summary", "*.fst.var"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], params=COMMON_PLINK_PARAMS + [{"key": "population_pheno", "label": "Population phenotype name", "type": "string", "default": "GROUP", "required": False, "replace_arg_after": "--fst", "help": "Categorical phenotype or PSAM column used to define populations."}]),
    plink_function(key="pgen-info", label="PGEN information (--pgen-info)", category="Basic statistics", description="Report PGEN metadata and validation information.", base_args=["--pgen-info"], outputs=["*.pgen-info"], input_groups=[PLINK2_PFILE_GROUP]),
    plink_function(key="pgen-diff", label="PGEN diff (--pgen-diff)", category="Pairwise diffs", description="Compare two genotype/dosage datasets.", base_args=[], outputs=["*.pdiff"], input_groups=[PLINK2_PDIFF_GROUP]),
    plink_function(key="sample-diff", label="Sample diff (--sample-diff)", category="Pairwise diffs", description="Report genotype/dosage differences between samples.", base_args=["--sample-diff"], outputs=["*.sdiff"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], params=COMMON_PLINK_PARAMS + [{"key": "sample_a", "label": "Baseline sample ID", "type": "string", "default": "ADM001", "required": True}, {"key": "sample_b", "label": "Comparison sample ID", "type": "string", "default": "ADM002", "required": True}]),
    plink_function(key="indep", label="LD pruning (--indep-pairwise)", category="Linkage disequilibrium", description="Generate LD-pruned variant lists.", base_args=["--indep-pairwise", "50", "5", "0.2"], outputs=["*.prune.in", "*.prune.out"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="r2-unphased", label="LD R2 unphased (--r2-unphased)", category="Linkage disequilibrium", description="Compute unphased LD R2 reports.", base_args=["--r2-unphased"], outputs=["*.vcor"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="r2-phased", label="LD R2 phased (--r2-phased)", category="Linkage disequilibrium", description="Compute phased LD R2 reports.", base_args=["--r2-phased"], outputs=["*.vcor"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="ld", label="Single-pair LD (--ld)", category="Linkage disequilibrium", description="Report detailed LD for a specified variant pair.", base_args=["--ld"], outputs=["*.ld"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], params=COMMON_PLINK_PARAMS + [{"key": "variant_a", "label": "Variant A", "type": "string", "default": "", "required": True}, {"key": "variant_b", "label": "Variant B", "type": "string", "default": "", "required": True}]),
    plink_function(key="make-grm-bin", label="GRM/covariance (--make-grm-bin)", category="Relationship/covariance", description="Create relationship/covariance matrices.", base_args=["--make-grm-bin"], outputs=["*.grm.bin", "*.grm.N.bin", "*.grm.id"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[deepcopy(PLINK2_READ_FREQ_INPUT)]),
    plink_function(key="make-king", label="KING relationship (--make-king)", category="Relationship/covariance", description="Compute KING robust kinship matrices/tables.", base_args=["--make-king-table"], outputs=["*.kin0", "*.king"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="king-cutoff", label="KING relatedness pruning (--king-cutoff)", category="Relationship/covariance", description="Remove close relatives by KING kinship threshold.", base_args=["--king-cutoff", "0.0884"], outputs=["*.king.cutoff.in.id", "*.king.cutoff.out.id"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP]),
    plink_function(key="pca", label="Principal components (--pca)", category="Population stratification", description="Compute PCA eigenvectors/eigenvalues.", base_args=["--pca", "20"], outputs=["*.eigenvec", "*.eigenval", "*.eigenvec.allele"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[deepcopy(PLINK2_READ_FREQ_INPUT)], params=COMMON_PLINK_PARAMS + [{"key": "components", "label": "Components", "type": "integer", "default": 20, "replace_arg_after": "--pca"}]),
    plink_function(key="score", label="Linear scoring (--score)", category="Scoring", description="Compute sample scores from variant weight files.", base_args=[], outputs=["*.sscore"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "score_file", "label": "Score file", "kind": "text_table", "required": True, "flag": "--score", "hint": "Variant/allele/effect weight table."}, deepcopy(PLINK2_READ_FREQ_INPUT)]),
    plink_function(key="score-list", label="Batch scoring (--score-list)", category="Scoring", description="Run multiple score files in a single job.", base_args=[], outputs=["*.sscore"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "score_list", "label": "Score list", "kind": "text_table", "required": True, "flag": "--score-list", "hint": "List of score files/job-local paths."}, deepcopy(PLINK2_READ_FREQ_INPUT)]),
    plink_function(key="variant-score", label="Variant scoring (--variant-score)", category="Scoring", description="Score variants from sample weights.", base_args=[], outputs=["*.vscore"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "variant_score_file", "label": "Variant score input", "kind": "text_table", "required": True, "flag": "--variant-score", "hint": "Sample weight table for variant scoring."}]),
    plink_function(key="glm", label="GWAS regression (--glm)", category="Association analysis", description="Run PLINK 2 linear/logistic/Firth regression.", base_args=["--glm"], outputs=["*.glm.linear", "*.glm.logistic", "*.glm.firth", "*.glm.hybrid"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "pheno", "label": "Phenotype file", "kind": "text_table", "required": False, "flag": "--pheno", "hint": "Phenotype table."}, {"key": "covar", "label": "Covariate file", "kind": "text_table", "required": False, "flag": "--covar", "hint": "Covariate table."}]),
    plink_function(key="gwas-ssf", label="GWAS-SSF export (--gwas-ssf)", category="Association analysis", description="Convert an existing PLINK 2 association report into GWAS-SSF format.", base_args=[], outputs=["*.ssf.tsv"], input_groups=[{"key": "assoc_report", "label": "Association report", "hint": "Upload an existing PLINK 2 .glm report to convert into GWAS-SSF format.", "files": [{"key": "assoc_report", "label": "Association report", "kind": "text_table", "required": True, "extensions": [".glm.linear", ".glm.logistic", ".txt", ".tsv"]}]}]),
    plink_function(key="adjust-file", label="Multiple-testing adjustment (--adjust-file)", category="Association analysis", description="Apply multiple-testing corrections to association reports.", base_args=[], outputs=["*.adjusted"], input_groups=[{"key": "assoc_report", "label": "Association report", "hint": "Upload a PLINK 2 association report.", "files": [{"key": "assoc_report", "label": "Association report", "kind": "text_table", "required": True, "extensions": [".glm.linear", ".glm.logistic", ".txt", ".tsv"]}]}], params=COMMON_PLINK_PARAMS),
    plink_function(key="clump", label="LD clumping (--clump)", category="Report postprocessing", description="Perform LD clumping of GWAS summary results.", base_args=[], outputs=["*.clumps", "*.clumped"], input_groups=[PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP], extra_inputs=[{"key": "clump_file", "label": "Association result file", "kind": "text_table", "required": True, "flag": "--clump", "hint": "Summary statistics with variant ID and p-value columns."}]),
]

GCTA_GRM_GROUP = {
    "key": "gcta_grm",
    "label": "GCTA GRM fileset",
    "hint": "Upload the matching .grm.bin, .grm.N.bin, and .grm.id files from the same GCTA GRM prefix.",
    "files": [
        {"key": "grm_bin", "label": "GRM binary matrix", "kind": "gcta_grm_bin", "required": True, "extensions": [".grm.bin"]},
        {"key": "grm_nbin", "label": "GRM sample-count matrix", "kind": "gcta_grm_nbin", "required": True, "extensions": [".grm.N.bin"]},
        {"key": "grm_id", "label": "GRM sample IDs", "kind": "gcta_grm_id", "required": True, "extensions": [".grm.id"]},
    ],
}

GCTA_COMMON_PARAMS = [
    {"key": "thread_num", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "flag": "--thread-num", "min": 1, "help": "Number of CPU threads passed to GCTA."},
    {"key": "maf", "label": "Minimum MAF", "type": "float", "default": "", "required": False, "flag": "--maf", "min": 0, "max": 0.5, "help": "Optional minor-allele-frequency filter applied before GCTA analysis."},
    {"key": "autosome", "label": "Restrict to autosomes", "type": "boolean", "default": False, "required": False, "flag": "--autosome", "help": "Limits analysis to autosomal chromosomes only."},
    {"key": "advanced_flags", "label": "Advanced GCTA flags", "type": "raw_flags", "default": "", "required": False, "help": "Optional expert-only GCTA arguments. Paths must refer to uploaded files or job-local outputs."},
]

GCTA_MAKE_GRM_PARAMS = deepcopy(GCTA_COMMON_PARAMS)

GCTA_PCA_PARAMS = deepcopy(GCTA_COMMON_PARAMS) + [
    {"key": "components", "label": "Principal components", "type": "integer", "default": 20, "required": False, "min": 1, "replace_arg_after": "--pca", "help": "Number of principal components to calculate from the uploaded GRM."},
]

GCTA_REML_PARAMS = [
    {"key": "thread_num", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "flag": "--thread-num", "min": 1, "help": "Number of CPU threads passed to GCTA REML."},
    {"key": "mpheno", "label": "Phenotype column index", "type": "integer", "default": "", "required": False, "flag": "--mpheno", "min": 1, "help": "Optional 1-based phenotype column index to analyze from the uploaded phenotype table."},
    {"key": "prevalence", "label": "Disease prevalence", "type": "float", "default": "", "required": False, "flag": "--prevalence", "min": 0, "max": 1, "help": "Optional prevalence used when approximating heritability on the liability scale for case-control traits."},
    {"key": "advanced_flags", "label": "Advanced GCTA flags", "type": "raw_flags", "default": "", "required": False, "help": "Optional expert-only GCTA arguments. Paths must refer to uploaded files or job-local outputs."},
]

GCTA_COJO_PARAMS = [
    {"key": "thread_num", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "flag": "--thread-num", "min": 1, "help": "Number of CPU threads passed to GCTA COJO."},
    {"key": "cojo_p", "label": "COJO significance threshold", "type": "float", "default": 5e-8, "required": False, "flag": "--cojo-p", "min": 0, "help": "Selection p-value threshold for stepwise COJO analysis."},
    {"key": "cojo_wind", "label": "COJO window (Kb)", "type": "integer", "default": 10000, "required": False, "flag": "--cojo-wind", "min": 1, "help": "Window size in kilobases used for joint-model selection around candidate loci."},
    {"key": "advanced_flags", "label": "Advanced GCTA flags", "type": "raw_flags", "default": "", "required": False, "help": "Optional expert-only GCTA arguments. Paths must refer to uploaded files or job-local outputs."},
]

GCTA_LD_PARAMS = deepcopy(GCTA_COMMON_PARAMS) + [
    {"key": "ld_wind", "label": "LD window (markers)", "type": "integer", "default": 2000, "required": False, "flag": "--ld-wind", "min": 1, "help": "Number of markers included in the LD window around each target SNP."},
    {"key": "ld_sig", "label": "LD significance threshold", "type": "float", "default": 0.05, "required": False, "flag": "--ld-sig", "min": 0, "max": 1, "help": "P-value threshold used to report LD neighbours for the requested SNPs."},
]

GCTA_FUNCTIONS = [
    {
        "key": "make-grm",
        "label": "Genetic relationship matrix (--make-grm-bin)",
        "category": "Relationship matrix",
        "description": "Build a GCTA genetic relationship matrix (GRM) from a PLINK fileset for downstream PCA and REML analyses.",
        "command_style": "gcta",
        "base_args": ["--make-grm-bin"],
        "input_groups": [PLINK_BFILE_GROUP],
        "extra_inputs": [],
        "parameters": GCTA_MAKE_GRM_PARAMS,
        "output_patterns": ["*.grm.bin", "*.grm.N.bin", "*.grm.id", "*.log"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Builds a binary GRM for downstream REML/PCA analyses in GCTA.",
    },
    {
        "key": "pca",
        "label": "PCA from GRM (--pca)",
        "category": "Population structure",
        "description": "Compute principal components and eigenvalues from an uploaded GCTA GRM.",
        "command_style": "gcta",
        "base_args": ["--pca", "20"],
        "input_groups": [GCTA_GRM_GROUP],
        "extra_inputs": [],
        "parameters": GCTA_PCA_PARAMS,
        "output_patterns": ["*.eigenvec", "*.eigenval", "*.log"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Uses a precomputed GRM to derive principal components in GCTA.",
    },
    {
        "key": "reml",
        "label": "GREML heritability (--reml)",
        "category": "Heritability",
        "description": "Estimate SNP-based heritability from a GRM and phenotype file with optional covariates.",
        "command_style": "gcta",
        "base_args": ["--reml"],
        "input_groups": [GCTA_GRM_GROUP],
        "extra_inputs": [
            {"key": "pheno", "label": "Phenotype file", "kind": "phenotype_table", "required": True, "flag": "--pheno", "hint": "Phenotype table with IID or FID/IID and one or more trait columns."},
            {"key": "qcovar", "label": "Quantitative covariates", "kind": "covariate_table", "required": False, "flag": "--qcovar", "hint": "Optional quantitative covariate file such as age or PCs."},
            {"key": "covar", "label": "Categorical covariates", "kind": "covariate_table", "required": False, "flag": "--covar", "hint": "Optional categorical covariate file such as sex or batch."},
            {"key": "keep", "label": "Sample keep list", "kind": "sample_list", "required": False, "flag": "--keep", "hint": "Optional one-sample-per-line subset file."},
        ],
        "parameters": GCTA_REML_PARAMS,
        "output_patterns": ["*.hsq", "*.log"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Runs single-component GREML on a precomputed GRM.",
    },
    {
        "key": "cojo-slct",
        "label": "COJO stepwise selection (--cojo-slct)",
        "category": "Summary statistics",
        "description": "Run conditional and joint multiple-SNP analysis from GWAS summary statistics using an LD reference panel.",
        "command_style": "gcta",
        "base_args": ["--cojo-slct"],
        "input_groups": [PLINK_BFILE_GROUP],
        "extra_inputs": [
            {"key": "cojo_file", "label": "COJO summary statistics", "kind": "gwas_summary", "required": True, "flag": "--cojo-file", "hint": "GWAS summary table containing SNP, allele, effect, SE, p-value, and sample-size columns."},
        ],
        "parameters": GCTA_COJO_PARAMS,
        "output_patterns": ["*.jma.cojo", "*.ldr.cojo", "*.cma.cojo", "*.log"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Performs stepwise COJO analysis from summary statistics plus a PLINK LD reference panel.",
    },
    {
        "key": "ld",
        "label": "Pairwise LD report (--ld)",
        "category": "LD analysis",
        "description": "Calculate pairwise LD statistics around one or more target SNPs from a PLINK reference fileset.",
        "command_style": "gcta",
        "base_args": [],
        "input_groups": [PLINK_BFILE_GROUP],
        "extra_inputs": [
            {"key": "ld_snps", "label": "Target SNP list", "kind": "variant_list", "required": True, "flag": "--ld", "hint": "One SNP identifier per line for LD reporting."},
        ],
        "parameters": GCTA_LD_PARAMS,
        "output_patterns": ["*.rsq.ld", "*.r.ld", "*.snp.ld", "*.log"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Reports LD around target SNPs from a PLINK LD reference panel.",
    },
]

BEAGLE_PARAMS = [
    {"key": "java_memory_gb", "label": "Java memory (GB)", "type": "integer", "default": 8, "min": 1, "required": True},
    {"key": "burnin", "label": "Burn-in iterations", "type": "integer", "default": 3, "min": 1, "required": False},
    {"key": "iterations", "label": "Phasing iterations", "type": "integer", "default": 12, "min": 1, "required": False},
    {"key": "phase-states", "label": "Phase states", "type": "integer", "default": 280, "min": 1, "required": False},
    {"key": "impute", "label": "Impute ungenotyped markers", "type": "boolean", "default": True, "required": False},
    {"key": "imp-states", "label": "Imputation states", "type": "integer", "default": 1600, "min": 1, "required": False},
    {"key": "imp-segment", "label": "Minimum imputation segment cM", "type": "float", "default": 6.0, "min": 0, "required": False},
    {"key": "imp-step", "label": "Imputation step cM", "type": "float", "default": 0.1, "min": 0, "required": False},
    {"key": "imp-nsteps", "label": "Imputation steps", "type": "integer", "default": 7, "min": 2, "required": False},
    {"key": "cluster", "label": "Cluster cM", "type": "float", "default": 0.005, "min": 0, "required": False},
    {"key": "ap", "label": "Output AP fields", "type": "boolean", "default": False, "required": False},
    {"key": "gp", "label": "Output GP fields", "type": "boolean", "default": False, "required": False},
    {"key": "ne", "label": "Effective population size", "type": "integer", "default": 100000, "min": 1, "required": False},
    {"key": "em", "label": "Estimate ne/err by EM", "type": "boolean", "default": True, "required": False},
    {"key": "window", "label": "Window cM", "type": "float", "default": 40.0, "min": 0, "required": False},
    {"key": "window-markers", "label": "Window markers", "type": "integer", "default": 4000000, "min": 100000, "required": False},
    {"key": "overlap", "label": "Overlap cM", "type": "float", "default": 2.0, "min": 0, "required": False},
    {"key": "seed", "label": "Random seed", "type": "integer", "default": -99999, "required": False},
    {"key": "nthreads", "label": "Threads", "type": "integer", "default": 2, "min": 1, "required": False},
    {"key": "chrom", "label": "Chromosome interval", "type": "string", "default": "", "required": False, "help": "Optional interval like chr1:10000-20000."},
    {"key": "advanced_flags", "label": "Advanced Beagle arguments", "type": "raw_kv", "default": "", "required": False},
]

BEAGLE_COMMON_GROUP = {
    "key": "beagle_gt",
    "label": "Beagle genotype input",
    "hint": "Upload VCF/VCF.GZ with a GT FORMAT field. Reference imputation can additionally use .bref3, .vcf, or .vcf.gz.",
    "files": [
        {"key": "gt", "label": "Study genotype VCF", "kind": "vcf", "required": True, "extensions": [".vcf", ".vcf.gz"]},
    ],
}

BEAGLE_FUNCTIONS = [
    {"key": "phase", "label": "Genotype phasing", "category": "Phasing", "description": "Phase genotypes and impute sporadic missing genotypes from a target VCF.", "command_style": "java_kv", "base_args": [], "input_groups": [BEAGLE_COMMON_GROUP], "extra_inputs": [{"key": "map", "label": "Genetic map", "kind": "plink_map", "required": False, "kv_name": "map", "hint": "PLINK-format genetic map in cM units."}, {"key": "excludesamples", "label": "Excluded samples", "kind": "sample_list", "required": False, "kv_name": "excludesamples", "hint": "One sample ID per line."}, {"key": "excludemarkers", "label": "Excluded markers", "kind": "variant_list", "required": False, "kv_name": "excludemarkers", "hint": "One marker ID or CHROM:POS per line."}], "parameters": BEAGLE_PARAMS, "output_patterns": ["*.vcf.gz", "*.log"], "supports_multiple_outputs": True},
    {"key": "impute", "label": "Reference-panel imputation", "category": "Imputation", "description": "Phase target genotypes and impute untyped variants from a reference panel.", "command_style": "java_kv", "base_args": [], "input_groups": [BEAGLE_COMMON_GROUP], "extra_inputs": [{"key": "ref", "label": "Reference panel", "kind": "beagle_ref", "required": True, "kv_name": "ref", "hint": ".bref3 is preferred; .vcf and .vcf.gz are also accepted."}, {"key": "map", "label": "Genetic map", "kind": "plink_map", "required": False, "kv_name": "map", "hint": "PLINK-format genetic map in cM units."}], "parameters": BEAGLE_PARAMS, "output_patterns": ["*.vcf.gz", "*.log"], "supports_multiple_outputs": True},
    {"key": "chrom-interval", "label": "Chromosome interval analysis", "category": "Region workflows", "description": "Run phasing/imputation on one chromosome or interval.", "command_style": "java_kv", "base_args": [], "input_groups": [BEAGLE_COMMON_GROUP], "extra_inputs": [{"key": "ref", "label": "Reference panel", "kind": "beagle_ref", "required": False, "kv_name": "ref", "hint": "Optional reference .bref3/.vcf/.vcf.gz."}, {"key": "map", "label": "Genetic map", "kind": "plink_map", "required": False, "kv_name": "map", "hint": "PLINK-format genetic map in cM units."}], "parameters": BEAGLE_PARAMS, "output_patterns": ["*.vcf.gz", "*.log"], "supports_multiple_outputs": True},
]

FLARE_PARAMS = [
    {"key": "java_memory_gb", "label": "Java memory (GB)", "type": "integer", "default": 8, "min": 1, "required": True},
    {"key": "probs", "label": "Output posterior ancestry probabilities", "type": "boolean", "default": False, "required": False},
    {"key": "em", "label": "Estimate model parameters", "type": "boolean", "default": True, "required": False},
    {"key": "array", "label": "Array-mode marker handling", "type": "boolean", "default": False, "required": False},
    {"key": "min-maf", "label": "Minimum reference MAF", "type": "float", "default": "", "required": False},
    {"key": "min-mac", "label": "Minimum reference minor allele count", "type": "integer", "default": "", "required": False},
    {"key": "gen", "label": "Generations since admixture", "type": "float", "default": "", "required": False},
    {"key": "nthreads", "label": "Threads", "type": "integer", "default": 2, "min": 1, "required": False},
    {"key": "seed", "label": "Random seed", "type": "integer", "default": 20240601, "required": False},
    {"key": "advanced_flags", "label": "Advanced Flare arguments", "type": "raw_kv", "default": "", "required": False},
]

FLARE_GROUP = {
    "key": "flare_local_ancestry",
    "label": "Flare local ancestry inputs",
    "hint": "Upload phased, non-missing study/reference VCF or bref3 files, a reference-panel map, and a PLINK-format genetic map.",
    "files": [
        {"key": "ref", "label": "Reference VCF/bref3", "kind": "vcf_or_bref3", "required": True, "extensions": [".vcf", ".vcf.gz", ".bref3"]},
        {"key": "ref-panel", "label": "Reference panel file", "kind": "ref_panel", "required": True, "extensions": [".txt", ".panel"]},
        {"key": "gt", "label": "Study genotype VCF/bref3", "kind": "vcf_or_bref3", "required": True, "extensions": [".vcf", ".vcf.gz", ".bref3"]},
        {"key": "map", "label": "Genetic map", "kind": "plink_map", "required": True, "extensions": [".map"]},
    ],
}

FLARE_EXTRA_INPUTS = [
    {"key": "model", "label": "Model file", "kind": "flare_model", "required": False, "kv_name": "model", "hint": "Optional Flare model file."},
    {"key": "gt-samples", "label": "Study sample subset file", "kind": "sample_list", "required": False, "kv_name": "gt-samples", "hint": "Optional file with one study sample ID per line."},
    {"key": "excludemarkers", "label": "Markers to exclude", "kind": "variant_list", "required": False, "kv_name": "excludemarkers", "hint": "One marker ID or CHROM:POS per line."},
]

FLARE_FUNCTIONS = [
    {"key": "local-ancestry", "label": "Local ancestry inference", "category": "Local ancestry", "description": "Infer local ancestry for phased admixed study samples.", "command_style": "java_kv", "base_args": [], "input_groups": [FLARE_GROUP], "extra_inputs": FLARE_EXTRA_INPUTS, "parameters": FLARE_PARAMS, "output_patterns": ["*.log", "*.model", "*.anc.vcf.gz", "*.global.anc.gz"], "supports_multiple_outputs": True},
    {"key": "local-ancestry-probs", "label": "Local ancestry with posterior probabilities", "category": "Local ancestry", "description": "Infer local ancestry and include posterior ancestry probabilities in the output VCF.", "command_style": "java_kv", "base_args": ["probs=true"], "input_groups": [FLARE_GROUP], "extra_inputs": [{"key": "model", "label": "Model file", "kind": "flare_model", "required": False, "kv_name": "model", "hint": "Optional Flare model file."}], "parameters": FLARE_PARAMS, "output_patterns": ["*.log", "*.model", "*.anc.vcf.gz", "*.global.anc.gz"], "supports_multiple_outputs": True},
    {"key": "model-estimation", "label": "Model estimation run", "category": "Model building", "description": "Estimate model parameters and save the model for reuse across chromosomes.", "command_style": "java_kv", "base_args": ["em=true"], "input_groups": [FLARE_GROUP], "extra_inputs": [], "parameters": FLARE_PARAMS, "output_patterns": ["*.log", "*.model", "*.anc.vcf.gz", "*.global.anc.gz"], "supports_multiple_outputs": True},
    {"key": "model-reuse", "label": "Reuse fixed model", "category": "Model building", "description": "Run local ancestry inference with an existing model and EM disabled.", "command_style": "java_kv", "base_args": ["em=false"], "input_groups": [FLARE_GROUP], "extra_inputs": [{"key": "model", "label": "Model file", "kind": "flare_model", "required": True, "kv_name": "model", "hint": "Flare model file produced by an earlier run."}], "parameters": FLARE_PARAMS, "output_patterns": ["*.log", "*.model", "*.anc.vcf.gz", "*.global.anc.gz"], "supports_multiple_outputs": True},
]

ASSOCIATION_GWAS_PARAMS = [
    {"key": "trait_type", "label": "Trait type", "type": "choice", "default": "quantitative", "choices": ["quantitative", "binary"], "required": True, "help": "Select quantitative for linear regression or binary for case-control logistic-style PLINK2 --glm output."},
    {"key": "pheno_name", "label": "Phenotype column", "type": "string", "default": "TRAIT", "required": False, "help": "Column name in the phenotype file to analyze. Leave blank when the file contains only one phenotype column."},
    {"key": "covar_names", "label": "Covariate columns", "type": "string", "default": "", "required": False, "help": "Comma-separated covariate column names to include from the covariate file."},
    {"key": "covar_variance_standardize", "label": "Standardize covariates", "type": "boolean", "default": True, "required": False, "help": "Passes PLINK2 --covar-variance-standardize when covariates are uploaded; this avoids scale-related regression failures for variables such as age and PCs."},
    {"key": "maf", "label": "Minimum MAF", "type": "float", "default": "", "required": False, "min": 0, "max": 0.5, "help": "Optional PLINK2 minor-allele-frequency filter applied before association testing."},
    {"key": "geno", "label": "Variant missingness threshold", "type": "float", "default": "", "required": False, "min": 0, "max": 1, "help": "Optional PLINK2 variant missingness filter applied before association testing."},
    {"key": "mind", "label": "Sample missingness threshold", "type": "float", "default": "", "required": False, "min": 0, "max": 1, "help": "Optional PLINK2 sample missingness filter applied before association testing."},
    {"key": "threads", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "min": 1, "help": "Number of CPU threads passed to PLINK2."},
    {"key": "memory_mb", "label": "Memory (MB)", "type": "integer", "default": 4096, "required": False, "min": 640, "help": "Approximate PLINK2 memory budget in megabytes."},
    {"key": "glm_modifiers", "label": "PLINK2 --glm modifiers", "type": "string", "default": "hide-covar", "required": False, "help": "Optional PLINK2 --glm modifiers such as hide-covar, firth-fallback, omit-ref, or sex."},
]

ASSOCIATION_GWAS_EXTRA_INPUTS = [
    {"key": "pheno", "label": "Phenotype file", "kind": "phenotype_table", "required": True, "hint": "Tabular phenotype file with IID or FID/IID and a trait column. Default trait column: TRAIT."},
    {"key": "covar", "label": "Covariate file", "kind": "covariate_table", "required": False, "hint": "Optional covariate table with IID or FID/IID plus covariate columns such as age, sex, or PCs."},
]

TWAS_SUMMARY_GROUP = {
    "key": "twas_summary",
    "label": "GWAS summary statistics",
    "hint": "Upload GWAS summary statistics with SNP, allele, beta/p-value or z-score columns for S-PrediXcan.",
    "files": [
        {"key": "gwas", "label": "GWAS summary statistics", "kind": "gwas_summary", "required": True, "extensions": [".txt", ".tsv", ".csv", ".gz"]},
    ],
}

TWAS_PARAMS = [
    {"key": "snp_column", "label": "SNP column", "type": "string", "default": "SNP", "required": True, "help": "Column in the GWAS summary statistics containing variant IDs that match the prediction model."},
    {"key": "effect_allele_column", "label": "Effect allele column", "type": "string", "default": "A1", "required": True, "help": "GWAS column containing the effect allele."},
    {"key": "non_effect_allele_column", "label": "Non-effect allele column", "type": "string", "default": "A2", "required": True, "help": "GWAS column containing the non-effect allele."},
    {"key": "beta_column", "label": "Beta column", "type": "string", "default": "BETA", "required": False, "help": "GWAS effect-size column. Used when present for TWAS effect-size estimates."},
    {"key": "se_column", "label": "Standard error column", "type": "string", "default": "", "required": False, "help": "Optional GWAS standard-error column."},
    {"key": "pvalue_column", "label": "P-value column", "type": "string", "default": "P", "required": False, "help": "GWAS p-value column. Used when z-scores are not supplied or for input validation."},
    {"key": "zscore_column", "label": "Z-score column", "type": "string", "default": "ZSCORE", "required": False, "help": "GWAS z-score column. S-PrediXcan uses this first when available."},
    {"key": "gwas_n", "label": "GWAS sample size", "type": "integer", "default": "", "required": False, "min": 1, "help": "Optional GWAS sample size used by MetaXcan inflation calibration when h2 is also supplied."},
    {"key": "gwas_h2", "label": "GWAS heritability", "type": "float", "default": "", "required": False, "min": 0, "max": 1, "help": "Optional GWAS heritability used by MetaXcan inflation calibration when N is also supplied."},
    {"key": "single_snp_model", "label": "Single-SNP model", "type": "boolean", "default": False, "required": False, "help": "Bypasses covariance use for prediction models containing one SNP per gene."},
    {"key": "gene_column", "label": "Annotation gene column", "type": "string", "default": "gene", "required": False, "help": "Column in the optional gene annotation file that matches the prediction model gene IDs."},
    {"key": "annotation_chr_column", "label": "Annotation chromosome column", "type": "string", "default": "CHR", "required": False, "help": "Column in the optional gene annotation file containing chromosome labels for plotting."},
    {"key": "annotation_pos_column", "label": "Annotation position column", "type": "string", "default": "P0", "required": False, "help": "Column in the optional gene annotation file containing gene start or representative position for plotting."},
]

ASSOCIATION_FUNCTIONS = [
    {
        "key": "gwas-plink2",
        "label": "GWAS with PLINK2 and Manhattan/QQ plots",
        "category": "GWAS",
        "description": "Run PLINK2 --glm from genotype, phenotype, and optional covariate inputs, then generate downloadable association results plus in-browser Manhattan and QQ plots.",
        "command_style": "association_gwas_plink2",
        "base_args": [],
        "input_groups": [PLINK2_PFILE_GROUP, PLINK_BFILE_GROUP, PLINK_VCF_GROUP],
        "extra_inputs": ASSOCIATION_GWAS_EXTRA_INPUTS,
        "parameters": ASSOCIATION_GWAS_PARAMS,
        "output_patterns": ["*.glm.*", "*.gwas_*.svg", "*.gwas_report.html", "*.gwas_top_hits.csv", "*.gwas_summary.json", "*.log", "*.txt"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Runs PLINK2 --glm and creates visualization artifacts from the resulting association table.",
    },
    {
        "key": "twas-spredixcan",
        "label": "TWAS with S-PrediXcan and gene plots",
        "category": "TWAS",
        "description": "Run MetaXcan S-PrediXcan from GWAS summary statistics, a prediction-model database, and SNP covariance, then generate downloadable TWAS results and browser-viewable gene association plots.",
        "command_style": "twas_spredixcan",
        "base_args": [],
        "input_groups": [TWAS_SUMMARY_GROUP],
        "extra_inputs": [
            {"key": "model_db", "label": "Prediction model database", "kind": "metaxcan_model_db", "required": True, "hint": "SQLite PredictDB/MetaXcan model database containing weights and extra tables."},
            {"key": "covariance", "label": "Model SNP covariance file", "kind": "metaxcan_covariance", "required": True, "hint": "Whitespace-delimited covariance file with GENE, RSID1, RSID2, and VALUE columns."},
            {"key": "gene_annotation", "label": "Gene annotation file", "kind": "gene_annotation", "required": False, "hint": "Optional table with gene, chromosome, and position columns for genomic TWAS plotting."},
        ],
        "parameters": TWAS_PARAMS,
        "output_patterns": ["*.spredixcan.csv", "*.twas_*.svg", "*.twas_report.html", "*.twas_top_hits.csv", "*.twas_summary.json", "*.metaxcan_*.txt"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Uses the downloaded hakyimlab/MetaXcan SPrediXcan.py backend.",
    },
]

FASTQ_SINGLE_GROUP = {
    "key": "fastq_single",
    "label": "Single-end FASTQ",
    "hint": "Upload one FASTQ/FASTQ.GZ read file.",
    "files": [
        {"key": "read1", "label": "Read 1 FASTQ", "kind": "fastq", "required": True, "extensions": [".fastq", ".fq", ".fastq.gz", ".fq.gz"]},
    ],
}

FASTQ_PAIRED_GROUP = {
    "key": "fastq_paired",
    "label": "Paired-end FASTQ",
    "hint": "Upload matching paired-end FASTQ/FASTQ.GZ files.",
    "files": [
        {"key": "read1", "label": "Read 1 FASTQ", "kind": "fastq", "required": True, "extensions": [".fastq", ".fq", ".fastq.gz", ".fq.gz"]},
        {"key": "read2", "label": "Read 2 FASTQ", "kind": "fastq", "required": True, "extensions": [".fastq", ".fq", ".fastq.gz", ".fq.gz"]},
    ],
}

DNA_FASTQ_SINGLE_GROUP = {
    "key": "dna_fastq_single",
    "label": "Single-end DNA FASTQ + reference",
    "hint": "Upload one DNA FASTQ/FASTQ.GZ file and a reference genome FASTA.",
    "files": [
        {"key": "read1", "label": "Read 1 FASTQ", "kind": "fastq", "required": True, "extensions": [".fastq", ".fq", ".fastq.gz", ".fq.gz"]},
        {"key": "reference", "label": "Reference genome FASTA", "kind": "fasta", "required": True, "extensions": [".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz"]},
    ],
}

DNA_FASTQ_PAIRED_GROUP = {
    "key": "dna_fastq_paired",
    "label": "Paired-end DNA FASTQ + reference",
    "hint": "Upload paired-end DNA FASTQ/FASTQ.GZ files and a reference genome FASTA.",
    "files": [
        {"key": "read1", "label": "Read 1 FASTQ", "kind": "fastq", "required": True, "extensions": [".fastq", ".fq", ".fastq.gz", ".fq.gz"]},
        {"key": "read2", "label": "Read 2 FASTQ", "kind": "fastq", "required": True, "extensions": [".fastq", ".fq", ".fastq.gz", ".fq.gz"]},
        {"key": "reference", "label": "Reference genome FASTA", "kind": "fasta", "required": True, "extensions": [".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz"]},
    ],
}

RNASEQ_ARCHIVE_GROUP = {
    "key": "rnaseq_archive",
    "label": "RNA-seq sample archive",
    "hint": "Upload a ZIP archive containing FASTQ files, a sample sheet, a transcriptome FASTA, and a transcript-to-gene map.",
    "files": [
        {"key": "reads_archive", "label": "FASTQ ZIP archive", "kind": "fastq_archive", "required": True, "extensions": [".zip"]},
        {"key": "sample_sheet", "label": "Sample sheet", "kind": "sample_sheet", "required": True, "extensions": [".txt", ".tsv", ".csv"]},
        {"key": "transcriptome", "label": "Transcriptome FASTA", "kind": "fasta", "required": True, "extensions": [".fa", ".fasta", ".fna", ".fa.gz", ".fasta.gz", ".fna.gz"]},
        {"key": "tx2gene", "label": "Transcript-to-gene mapping", "kind": "tx2gene", "required": True, "extensions": [".txt", ".tsv", ".csv"]},
    ],
}

FASTQC_PARAMS = [
    {"key": "threads", "label": "FastQC threads", "type": "integer", "default": 1, "required": False, "min": 1, "help": "Number of threads passed to FastQC for this QC job."},
]

DNA_VARIANT_PARAMS = [
    {"key": "sample_name", "label": "Sample name", "type": "string", "default": "dna_sample", "required": True, "help": "Read-group sample name written into the alignment and used throughout the variant-calling report."},
    {"key": "threads", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "min": 1, "help": "Threads used for fastp, BWA, samtools, and GATK pair-HMM execution."},
    {"key": "java_memory_mb", "label": "GATK Java memory (MB)", "type": "integer", "default": 4096, "required": False, "min": 1024, "help": "Maximum Java heap for GATK CreateSequenceDictionary, CollectAlignmentSummaryMetrics, and HaplotypeCaller."},
    {"key": "qualified_quality_phred", "label": "fastp quality threshold", "type": "integer", "default": 20, "required": False, "min": 1, "help": "Bases below this Phred score are treated as low-quality during fastp filtering."},
    {"key": "length_required", "label": "Minimum read length", "type": "integer", "default": 30, "required": False, "min": 1, "help": "Reads shorter than this after fastp trimming are discarded before alignment."},
    {"key": "min_base_quality_score", "label": "Minimum base quality for HaplotypeCaller", "type": "integer", "default": 18, "required": False, "min": 1, "help": "Minimum base quality score GATK HaplotypeCaller considers when evaluating evidence."},
    {"key": "call_conf", "label": "Calling confidence threshold", "type": "float", "default": 20.0, "required": False, "min": 0, "help": "Minimum phred-scaled confidence threshold for emitting variant calls from HaplotypeCaller."},
]

DNA_VARIANT_WORKFLOW_STEPS = [
    {"title": "1. Raw-read quality control", "description": "Runs FastQC on the uploaded FASTQ files so the user can inspect base quality, adapter content, GC distribution, and per-sequence quality before any filtering."},
    {"title": "2. Read trimming and filtering", "description": "Runs fastp to remove low-quality sequence and short reads, and writes cleaned FASTQ files plus machine-readable and HTML QC summaries."},
    {"title": "3. Post-trim quality control", "description": "Runs FastQC again on the trimmed reads so the user can compare QC before and after filtering."},
    {"title": "4. Reference preparation and alignment", "description": "Builds required reference indexes, aligns reads to the reference genome with BWA-MEM, and converts the alignment into sorted, indexed BAM output."},
    {"title": "5. Alignment quality control", "description": "Computes alignment QC summaries with samtools and GATK so the user can review mapping yield, alignment rate, and related BAM-level metrics."},
    {"title": "6. Variant calling and reporting", "description": "Runs GATK HaplotypeCaller to produce the VCF output, then assembles a browser-viewable summary report and JSON metadata for downstream review."},
]

RNASEQ_PARAMS = [
    {"key": "threads", "label": "CPU threads", "type": "integer", "default": 2, "required": False, "min": 1, "help": "Threads used for FastQC, fastp, and Salmon index/quantification steps."},
    {"key": "library_type", "label": "Salmon library type", "type": "choice", "default": "A", "choices": ["A", "U", "IU", "ISR", "SR"], "required": False, "help": "Salmon library specification. 'A' asks Salmon to infer the library type automatically."},
    {"key": "kmer_size", "label": "Salmon index k-mer size", "type": "integer", "default": 23, "required": False, "min": 11, "help": "K-mer size used when building the transcriptome index. Smaller values can help with very short transcripts."},
    {"key": "qualified_quality_phred", "label": "fastp quality threshold", "type": "integer", "default": 20, "required": False, "min": 1, "help": "Bases below this Phred score are treated as low-quality during fastp trimming/filtering."},
    {"key": "length_required", "label": "Minimum read length", "type": "integer", "default": 20, "required": False, "min": 1, "help": "Reads shorter than this after trimming are discarded before quantification."},
    {"key": "run_differential_expression", "label": "Run differential expression", "type": "boolean", "default": True, "required": False, "help": "When enabled, computes differential expression between two conditions using PyDESeq2 or a statistical fallback."},
    {"key": "reference_condition", "label": "Reference condition", "type": "string", "default": "control", "required": False, "help": "Condition name to use as the baseline/reference group for differential expression."},
    {"key": "contrast_condition", "label": "Contrast condition", "type": "string", "default": "treatment", "required": False, "help": "Condition name to compare against the reference condition for differential expression."},
    {"key": "min_gene_count", "label": "Minimum total gene count", "type": "integer", "default": 1, "required": False, "min": 0, "help": "Genes with lower total counts across all samples are filtered out before differential expression."},
]

RNASEQ_WORKFLOW_STEPS = [
    {"title": "1. Input archive and sample-sheet parsing", "description": "Extracts the uploaded FASTQ ZIP archive, validates the sample sheet, and matches each sample row to the FASTQ files it references."},
    {"title": "2. Raw-read quality control", "description": "Runs FastQC on each sample before trimming so the user can review base-quality trends and other raw-read QC metrics."},
    {"title": "3. Read trimming and filtering", "description": "Runs fastp for each sample to filter low-quality bases and short reads, writing per-sample HTML and JSON reports."},
    {"title": "4. Post-trim quality control", "description": "Runs FastQC on the cleaned reads so the user can compare pre-trim and post-trim QC."},
    {"title": "5. Transcriptome indexing and quantification", "description": "Builds a Salmon transcriptome index from the uploaded transcriptome FASTA, then quantifies each sample to produce transcript-level abundance estimates."},
    {"title": "6. Gene-level matrix generation", "description": "Aggregates transcript-level abundance to gene-level counts, TPM, and RPKM matrices using the uploaded transcript-to-gene map."},
    {"title": "7. Differential-expression analysis", "description": "When enabled, compares the selected contrast and reference conditions to produce a differential-expression results table and volcano plot."},
    {"title": "8. Reporting and export", "description": "Builds an RNA-seq summary report plus supporting TSV, JSON, plot, and command-log outputs for browser preview and download."},
]

FASTQC_FUNCTIONS = [
    {
        "key": "fastqc-report",
        "label": "Read quality control report",
        "category": "FASTQ QC",
        "description": "Run FastQC on single-end or paired-end FASTQ files and surface previewable HTML quality reports plus downloadable ZIP artifacts.",
        "command_style": "fastqc_qc",
        "base_args": [],
        "input_groups": [FASTQ_SINGLE_GROUP, FASTQ_PAIRED_GROUP],
        "extra_inputs": [],
        "parameters": FASTQC_PARAMS,
        "output_patterns": ["*.html", "*.zip", "*.txt"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Runs Babraham FastQC with extracted HTML reports for browser preview.",
    },
]

DNA_VARIANT_FUNCTIONS = [
    {
        "key": "gatk-variant-pipeline",
        "label": "DNA variant calling pipeline",
        "category": "Variant calling",
        "description": "Quality-control raw reads with FastQC, trim/filter with fastp, align to a reference with BWA, generate SAM/BAM plus alignment QC, and call variants with GATK HaplotypeCaller.",
        "command_style": "dna_variant_pipeline",
        "base_args": [],
        "input_groups": [DNA_FASTQ_SINGLE_GROUP, DNA_FASTQ_PAIRED_GROUP],
        "extra_inputs": [],
        "parameters": DNA_VARIANT_PARAMS,
        "workflow_steps": DNA_VARIANT_WORKFLOW_STEPS,
        "output_patterns": ["*.html", "*.zip", "*.txt", "*.json", "*.sam", "*.bam", "*.bai", "*.vcf.gz", "*.vcf.gz.tbi"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Runs FastQC, fastp, BWA, samtools, and GATK end-to-end for a single DNA sample.",
    },
]

RNASEQ_FUNCTIONS = [
    {
        "key": "salmon-expression-pipeline",
        "label": "RNA-seq expression and differential analysis",
        "category": "RNA-seq",
        "description": "Run FastQC and fastp on an archived batch of RNA-seq FASTQ files, quantify expression with Salmon, produce TPM/RPKM/count matrices, and optionally compute differential expression.",
        "command_style": "rnaseq_salmon_pipeline",
        "base_args": [],
        "input_groups": [RNASEQ_ARCHIVE_GROUP],
        "extra_inputs": [],
        "parameters": RNASEQ_PARAMS,
        "workflow_steps": RNASEQ_WORKFLOW_STEPS,
        "output_patterns": ["*.html", "*.zip", "*.txt", "*.json", "*.tsv", "*.svg", "*.sf"],
        "supports_multiple_outputs": True,
        "documentation_hint": "Uses transcriptome-based Salmon quantification with optional downstream differential-expression analysis.",
    },
]

TOOLS = [
    {
        "key": "fastqc",
        "label": "FASTQC",
        "version_label": "0.12.1",
        "description": "FASTQ read-quality visualization and QC reporting for sequencing data.",
        "binary_setting": "FASTQC_BIN",
        "documentation_url": "https://www.bioinformatics.babraham.ac.uk/projects/fastqc/",
        "functions": FASTQC_FUNCTIONS,
    },
    {
        "key": "plink19",
        "label": "PLINK 1.9",
        "version_label": "1.9",
        "description": "Classic PLINK workflows for genotype QC, association testing, LD, relatedness, PCA, reporting, scoring, and file conversion.",
        "binary_setting": "PLINK19_BIN",
        "documentation_url": "https://www.cog-genomics.org/plink/1.9/",
        "functions": PLINK19_FUNCTIONS,
    },
    {
        "key": "plink20",
        "label": "PLINK 2.0",
        "version_label": "2.0",
        "description": "Modern PLINK workflows for PGEN-native data management, scalable QC, GWAS regression, scoring, LD, PCA, and relationship analyses.",
        "binary_setting": "PLINK20_BIN",
        "documentation_url": "https://www.cog-genomics.org/plink/2.0/",
        "functions": PLINK2_FUNCTIONS,
    },
    {
        "key": "gcta",
        "label": "GCTA",
        "version_label": "1.95",
        "description": "Genome-wide Complex Trait Analysis workflows for GRM building, PCA, heritability estimation, COJO summary-statistics analysis, and LD reporting.",
        "binary_setting": "GCTA_BIN",
        "documentation_url": "https://yanglab.westlake.edu.cn/software/gcta/",
        "functions": GCTA_FUNCTIONS,
    },
    {
        "key": "beagle",
        "label": "BEAGLE",
        "version_label": "5.5",
        "description": "Java-based genotype phasing and reference-panel imputation workflows.",
        "jar_setting": "BEAGLE_JAR",
        "documentation_url": "https://faculty.washington.edu/browning/beagle/beagle.html",
        "functions": BEAGLE_FUNCTIONS,
    },
    {
        "key": "flare",
        "label": "FLARE",
        "version_label": "0.3.0",
        "description": "Java-based local ancestry inference from reference haplotypes and phased admixed study samples.",
        "jar_setting": "FLARE_JAR",
        "documentation_url": "https://github.com/browning-lab/flare",
        "functions": FLARE_FUNCTIONS,
    },
    {
        "key": "association",
        "label": "Association Studies",
        "version_label": "GWAS/TWAS",
        "description": "End-to-end GWAS and TWAS workflows with validated uploads, queued execution, Manhattan/QQ-style visualizations, top-hit tables, and downloadable result bundles.",
        "binary_setting": "PLINK20_BIN",
        "documentation_url": "https://www.cog-genomics.org/plink/2.0/assoc",
        "functions": ASSOCIATION_FUNCTIONS,
    },
    {
        "key": "variant",
        "label": "Variant Calling",
        "version_label": "FastQC/fastp/BWA/GATK",
        "description": "DNA variant-calling workflows from raw FASTQ through QC, alignment, BAM metrics, and GATK HaplotypeCaller VCF output.",
        "binary_setting": "GATK_BIN",
        "documentation_url": "https://gatk.broadinstitute.org/",
        "functions": DNA_VARIANT_FUNCTIONS,
    },
    {
        "key": "rnaseq",
        "label": "RNA-Seq",
        "version_label": "FastQC/fastp/Salmon",
        "description": "RNA-seq quantification workflows with FastQC, trimming, Salmon expression estimation, TPM/RPKM matrices, and optional differential expression.",
        "binary_setting": "SALMON_BIN",
        "documentation_url": "https://combine-lab.github.io/salmon/",
        "functions": RNASEQ_FUNCTIONS,
    },
]
