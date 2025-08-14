# === answers.py ===
# Smart, candidate-friendly answers for LinkedIn Easy Apply.

from typing import Optional

# ====== YOUR PERSONAL CONSTANTS ======
ADDRESS = "11-112, Gandhi Bomma Center, Gurazala, Guntur, Andhra Pradesh - 522415"
EXPECTED_SALARY_ANNUAL_INR = "700000"   # 7 LPA (your requirement)
EXPECTED_SALARY_USD = "500"             # when explicitly asked in USD
CURRENT_SALARY_ANNUAL_INR = "0"
DEGREE_INSTITUTE = "Amrita Vishwa Vidyapeetham, Coimbatore campus"

# Location dropdown preference (used to contains-match options)
LOCATION_DROPDOWN_PREFER = "Guntur"

# Global default for "years of experience" if not matched to a tool/domain
DEFAULT_YEARS_INT = "2"
DEFAULT_TOOL_YEARS = "2"

# ====== MASSIVE TOOL / DOMAIN MAP ======
TOOL_YEARS = {
    # Core dev / VCS / PM
    "git": DEFAULT_TOOL_YEARS, "github": DEFAULT_TOOL_YEARS, "gitlab": DEFAULT_TOOL_YEARS,
    "bitbucket": DEFAULT_TOOL_YEARS, "jira": DEFAULT_TOOL_YEARS, "jire": DEFAULT_TOOL_YEARS,
    "confluence": DEFAULT_TOOL_YEARS, "jenkins": DEFAULT_TOOL_YEARS, "ci/cd": DEFAULT_TOOL_YEARS,
    "cicd": DEFAULT_TOOL_YEARS,

    # Containers & orchestration
    "docker": DEFAULT_TOOL_YEARS, "kubernetes": DEFAULT_TOOL_YEARS, "k8s": DEFAULT_TOOL_YEARS, "helm": DEFAULT_TOOL_YEARS,

    # Programming / scripting
    "python": DEFAULT_TOOL_YEARS, "pandas": DEFAULT_TOOL_YEARS, "numpy": DEFAULT_TOOL_YEARS,
    "scikit-learn": DEFAULT_TOOL_YEARS, "sklearn": DEFAULT_TOOL_YEARS, "pyspark": DEFAULT_TOOL_YEARS,
    "java": DEFAULT_TOOL_YEARS, "scala": DEFAULT_TOOL_YEARS, "sql": DEFAULT_TOOL_YEARS,
    "bash": DEFAULT_TOOL_YEARS, "shell": DEFAULT_TOOL_YEARS, "linux": DEFAULT_TOOL_YEARS,

    # Data engineering stack
    "spark": DEFAULT_TOOL_YEARS, "hadoop": DEFAULT_TOOL_YEARS, "hive": DEFAULT_TOOL_YEARS,
    "presto": DEFAULT_TOOL_YEARS, "trino": DEFAULT_TOOL_YEARS, "kafka": DEFAULT_TOOL_YEARS,
    "flink": DEFAULT_TOOL_YEARS, "airflow": DEFAULT_TOOL_YEARS, "dbt": DEFAULT_TOOL_YEARS,
    "databricks": DEFAULT_TOOL_YEARS, "snowflake": DEFAULT_TOOL_YEARS, "bigquery": DEFAULT_TOOL_YEARS,
    "redshift": DEFAULT_TOOL_YEARS, "synapse": DEFAULT_TOOL_YEARS, "azure synapse": DEFAULT_TOOL_YEARS,
    "glue": DEFAULT_TOOL_YEARS, "athena": DEFAULT_TOOL_YEARS, "lakehouse": DEFAULT_TOOL_YEARS,

    # Databases
    "mysql": DEFAULT_TOOL_YEARS, "postgres": DEFAULT_TOOL_YEARS, "postgresql": DEFAULT_TOOL_YEARS,
    "sql server": DEFAULT_TOOL_YEARS, "mssql": DEFAULT_TOOL_YEARS, "oracle": DEFAULT_TOOL_YEARS,
    "mongodb": DEFAULT_TOOL_YEARS, "cassandra": DEFAULT_TOOL_YEARS, "redis": DEFAULT_TOOL_YEARS,
    "elasticsearch": DEFAULT_TOOL_YEARS,

    # Cloud
    "aws": DEFAULT_TOOL_YEARS, "s3": DEFAULT_TOOL_YEARS, "ec2": DEFAULT_TOOL_YEARS, "emr": DEFAULT_TOOL_YEARS,
    "lambda": DEFAULT_TOOL_YEARS, "azure": DEFAULT_TOOL_YEARS, "azure data factory": DEFAULT_TOOL_YEARS,
    "adf": DEFAULT_TOOL_YEARS, "azure databricks": DEFAULT_TOOL_YEARS, "synapse": DEFAULT_TOOL_YEARS,
    "gcp": DEFAULT_TOOL_YEARS, "google cloud": DEFAULT_TOOL_YEARS, "dataflow": DEFAULT_TOOL_YEARS,
    "dataproc": DEFAULT_TOOL_YEARS, "composer": DEFAULT_TOOL_YEARS, "pub/sub": DEFAULT_TOOL_YEARS, "pubsub": DEFAULT_TOOL_YEARS,

    # Infra-as-code, monitoring
    "terraform": DEFAULT_TOOL_YEARS, "ansible": DEFAULT_TOOL_YEARS, "grafana": DEFAULT_TOOL_YEARS,
    "prometheus": DEFAULT_TOOL_YEARS, "datadog": DEFAULT_TOOL_YEARS, "splunk": DEFAULT_TOOL_YEARS, "new relic": DEFAULT_TOOL_YEARS,

    # BI / viz
    "tableau": DEFAULT_TOOL_YEARS, "power bi": DEFAULT_TOOL_YEARS, "looker": DEFAULT_TOOL_YEARS, "superset": DEFAULT_TOOL_YEARS,

    # Networking
    "computer networking": DEFAULT_TOOL_YEARS, "network switches": DEFAULT_TOOL_YEARS,
    "routers": DEFAULT_TOOL_YEARS, "firewalls": DEFAULT_TOOL_YEARS, "nginx": DEFAULT_TOOL_YEARS, "apache": DEFAULT_TOOL_YEARS,

    # Domain buckets
    "data engineering": DEFAULT_TOOL_YEARS, "mlops": DEFAULT_TOOL_YEARS, "etl": DEFAULT_TOOL_YEARS, "elt": DEFAULT_TOOL_YEARS,
}

# ====== DROPDOWN defaults ======
_DROPDOWN_DEFAULTS = {
    # Education/eligibility
    "completed": "Yes",
    "bachelor": "Yes", "bachelors": "Yes", "bachelor's": "Yes",
    "master": "No", "masters": "No", "master's": "No",
    "iit/nit/vit": "No", "iit": "No", "nit": "No", "vit": "No",

    # Work preferences
    "onsite": "No",
    "commute": "Yes", "commuting": "Yes",
    "work authorization": "Yes", "authorized": "Yes",
    "sponsorship": "No", "visa": "No",
    "relocate": "Yes", "remote": "Yes", "hybrid": "Yes",

    # Timing / availability
    "notice period": "Immediately", "availability": "Immediately",

    # Location dropdowns
    "location": "Guntur, Andhra Pradesh, India",
    "city": "Guntur, Andhra Pradesh, India",

    # Team size / reports
    "largest number of employees": "1 to 5",
    "directly managed": "1 to 5",
    "managed employees": "1 to 5",
    "people managed": "1 to 5",
    "direct reports": "1 to 5",
    "team size": "1 to 5",

    # Misc
    "country code": "India (+91)",
}

# ====== Optional YAML overrides ======
try:
    import yaml  # type: ignore
    try:
        with open("additionalquestions.yaml", "r", encoding="utf-8") as f:
            YAML_DEFAULTS = yaml.safe_load(f) or {}
    except Exception:
        YAML_DEFAULTS = {}
except Exception:
    YAML_DEFAULTS = {}

# ------------------------- utilities -------------------------
def _contains(q: str, *keys: str) -> bool:
    q = (q or "").lower()
    return any(k in q for k in keys)

def _is_experience_question(q: str) -> bool:
    q = (q or "").lower()
    return ("how many" in q and "year" in q) or ("years of" in q) or ("years experience" in q) or ("experience do you have" in q)

def _pick_tool_years(q: str) -> Optional[str]:
    q = (q or "").lower()
    for key, val in TOOL_YEARS.items():
        if key in q:
            return val
    return None

def _yaml_lookup(label: str) -> Optional[str]:
    if not YAML_DEFAULTS:
        return None
    q = (label or "").lower()
    for k, ans in YAML_DEFAULTS.items():
        try:
            if k.lower() in q:
                return str(ans)
        except Exception:
            continue
    return None

def _is_location_question(q: str) -> bool:
    q = (q or "").lower()
    return any(word in q for word in [
        "location", "city", "current city", "current location", "preferred location",
        "job location", "job's location", "work location", "base location"
    ])

def _is_hiring_manager_message(q: str) -> bool:
    q = (q or "").lower()
    return any(k in q for k in [
        "message to the hiring manager",
        "your message to the hiring manager",
        "cover letter",
        "note to recruiter",
        "message to recruiter",
        "additional information (optional)"
    ])

# ------------------------- main entry -------------------------
def get_answer(label: str, typ: str) -> Optional[str]:
    """
    Return best-effort answer for a required field based on its label and type.
    Types: "dropdown", "radio", "number", "decimal", "text", "textarea".
    Always non-empty, validator-friendly values.
    """
    q = (label or "").strip().lower()
    t = (typ or "").strip().lower()

    # YAML overrides win
    y = _yaml_lookup(label)
    if y is not None:
        return y

    # ---------- Salary (USD) ----------
    if _contains(q, "usd", "dollar", "$") and _contains(q, "expected", "desired", "salary", "compensation", "pay", "rate"):
        return EXPECTED_SALARY_USD

    # ---------- Location ----------
    if _is_location_question(q):
        if t in ("dropdown", "radio"):
            return LOCATION_DROPDOWN_PREFER  # will contains-match e.g., "Guntur, Andhra Pradesh, India"
        return ADDRESS  # text inputs

    # ---------- Address lines ----------
    if _contains(q, "home address", "address", "street", "line 1", "line1", "line-1"):
        return ADDRESS

    # ---------- Salary (INR / CTC / LPA) ----------
    # Catch common phrasings, including "Expected CTC in LPA", "Expected LPA", etc.
    if _contains(q,
                 "expected salary", "expected ctc", "expected annual salary",
                 "expected compensation", "desired salary", "ctc in lpa", "lpa", "expected ctc in lpa"):
        return EXPECTED_SALARY_ANNUAL_INR

    # ---------- Current salary ----------
    if _contains(q, "current salary", "current ctc", "current annual salary", "present salary"):
        return CURRENT_SALARY_ANNUAL_INR

    # ---------- Education ----------
    if _contains(q, "completed") and _contains(q, "bachelor"):
        return "Yes"
    if _contains(q, "completed") and _contains(q, "master"):
        return "No"
    if _contains(q, "iit/nit/vit") or (_contains(q, "iit") and _contains(q, "b.tech")) or (_contains(q, "nit") and _contains(q, "b.tech")) or (_contains(q, "vit") and _contains(q, "b.tech")):
        return "No"
    if _contains(q, "where did you study", "college", "university", "institute", "institution"):
        return DEGREE_INSTITUTE

    # ---------- Work preferences ----------
    if _contains(q, "onsite") and _contains(q, "comfortable"):
        return "No"
    if _contains(q, "comfortable", "willing") and _contains(q, "commute", "commuting", "job's location", "job location"):
        return "Yes"

    # ---------- Team size / reports ----------
    if (_contains(q, "largest number of employees") or
        (_contains(q, "employees") and _contains(q, "manage")) or
        _contains(q, "directly managed", "people managed", "direct reports", "team size")):
        return "1 to 5" if t in ("dropdown", "radio") else "5"

    # ---------- Hiring manager message ----------
    if _is_hiring_manager_message(q):
        return (
            "Dear Hiring Manager,\n\n"
            "I am eager to bring my skills, adaptability, and passion for delivering results to contribute meaningfully to your team. "
            "My background includes successfully executing projects, solving complex problems, and collaborating effectively to achieve goals. "
            "I am confident in my ability to quickly adapt, learn, and add value in any role, and I am driven to help your organization succeed.\n\n"
            "Looking forward to the opportunity to contribute and grow with your team.\n\n"
            "Best regards,\n"
            "Kowsik Perumalla"
        )

    # ---------- Experience / Years ----------
    tool_years = _pick_tool_years(q)
    if tool_years is not None:
        return tool_years

    if _contains(q, "cloud") or _contains(q, "aws", "azure", "gcp", "cloud platform", "google cloud"):
        return DEFAULT_YEARS_INT
    if _contains(q, "data engineering"):
        return DEFAULT_YEARS_INT
    if _is_experience_question(q):
        return DEFAULT_YEARS_INT

    # ---------- Type-based fallbacks ----------
    if t in ("number", "numeric", "integer", "tel", "decimal"):
        # Keep safe integer default if nothing else matched
        return DEFAULT_YEARS_INT

    if t in ("dropdown", "radio"):
        for key, val in _DROPDOWN_DEFAULTS.items():
            if key in q:
                return val
        return "Yes"

    if t == "textarea":
        return (
            "I have 2 years of hands-on experience across Data Engineering and common tools like Docker, Jira, and Git/GitHub. "
            "I recently completed my B.Tech from Amrita Vishwa Vidyapeetham (Coimbatore campus)."
        )

    if t == "text":
        if "experience" in q or "year" in q or "years" in q:
            return "2"
        return "2"

    return DEFAULT_YEARS_INT
