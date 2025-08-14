# === linkedin.py ===
import os
import time
import random
import pickle

import utils, constants, config

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    ElementNotInteractableException,
    StaleElementReferenceException,
)

from answers import get_answer, _DROPDOWN_DEFAULTS

# ---------------- small helpers ----------------

def _exc_name(e): return type(e).__name__ if e else "Exception"
def _norm_text(s): return (s or "").strip().lower()

def _scroll_into_view(driver, el):
    try:
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    except Exception:
        pass

def _label_for_element(driver, el):
    # aria-label
    lab = el.get_attribute("aria-label")
    if lab: return lab

    # aria-labelledby
    labelledby = el.get_attribute("aria-labelledby")
    if labelledby:
        try:
            first = labelledby.split()[0]
            t = driver.find_element(By.ID, first).text.strip()
            if t: return t
        except Exception:
            pass

    # <label for="id">
    try:
        el_id = el.get_attribute("id") or ""
        if el_id:
            lab_el = driver.find_element(By.CSS_SELECTOR, f"label[for='{el_id}']")
            t = lab_el.text.strip()
            if t: return t
    except Exception:
        pass

    # nearest preceding label
    try:
        lab_el = el.find_element(By.XPATH, "preceding::label[1]")
        t = lab_el.text.strip()
        if t: return t
    except Exception:
        pass

    # ancestor header
    try:
        hdr = el.find_element(By.XPATH, "ancestor::*[self::section or self::div][1]//*[self::h2 or self::h3][1]")
        t = hdr.text.strip()
        if t: return t
    except Exception:
        pass

    # placeholder fallback
    try:
        ph = el.get_attribute("placeholder") or ""
        if ph.strip(): return ph
    except Exception:
        pass

    return ""

# --- label classifiers ---

def _is_address_line_label(label: str) -> bool:
    q = (label or "").lower()
    return any(k in q for k in ["home address", "address", "street", "line 1", "line1", "line-1"])

def _is_city_or_location_label(label: str) -> bool:
    q = (label or "").lower()
    return any(k in q for k in [
        "city", "location", "current city", "current location",
        "job location", "job's location", "work location", "base location",
        "preferred location"
    ])

def _is_salary_or_ctc_label(label: str) -> bool:
    q = (label or "").lower()
    return any(k in q for k in [
        "salary", "ctc", "compensation", "lpa", "expected ctc in lpa",
        "expected salary", "current salary", "expected ctc", "desired salary"
    ])

def _is_notice_label(label: str) -> bool:
    q = (label or "").lower()
    return "notice" in q

def _is_experience_label(label: str) -> bool:
    q = (label or "").lower()
    return "experience" in q or "years" in q or "year" in q

def _is_hiring_manager_message_label(label: str) -> bool:
    q = (label or "").lower()
    return any(k in q for k in [
        "message to the hiring manager", "your message to the hiring manager",
        "cover letter", "note to recruiter", "message to recruiter",
        "additional information (optional)"
    ])

def _is_important_label(label: str) -> bool:
    # fill even when not marked "required"
    return (
        _is_salary_or_ctc_label(label) or
        _is_notice_label(label) or
        _is_experience_label(label) or
        _is_city_or_location_label(label) or
        _is_address_line_label(label) or
        _is_hiring_manager_message_label(label)
    )

def _is_placeholder_option(opt):
    txt = (opt.text or "").strip().lower()
    val = (opt.get_attribute("value") or "").strip().lower()
    disabled = opt.get_attribute("disabled") == "true"
    placeholders = {
        "", "-", "--", "select", "select an option", "select option",
        "choose", "choose an option", "n/a", "na", "not applicable",
        "not-applicable", "none", "please select"
    }
    return disabled or (txt in placeholders) or (val in placeholders)

def _looks_numeric(label: str, pattern: str, inputmode: str) -> bool:
    q = (label or "").lower()
    return (
        inputmode == "numeric" or
        "year" in q or "years" in q or "experience" in q or
        "salary" in q or "ctc" in q or "compensation" in q or "lpa" in q or
        "enter a whole number" in q or "enter a decimal" in q or
        (pattern and any(ch.isdigit() for ch in pattern))
    )

def _wants_decimal(label: str, pattern: str) -> bool:
    q = (label or "").lower(); p = (pattern or "").lower()
    return ("decimal" in q or "0.0" in q or "larger than 0.0" in q) or ("decimal" in p or "0.0" in p)

def _clamp_whole_between_0_99(val: str) -> str:
    try: n = int(float(val))
    except Exception: n = 2
    n = max(0, min(99, n))
    return str(n)

def _ensure_decimal_positive(val: str) -> str:
    try:
        x = float(val)
        if x <= 0.0: x = 2.0
    except Exception:
        x = 2.0
    return f"{x:.1f}"

# --------------- robust dropdown selector ---------------

def choose_dropdown(driver, dropdown_container, prefer="Yes", timeout=8, logger=None):
    def log(msg):
        try: (logger.info if logger else print)(f"[dropdown] {msg}")
        except Exception: pass

    def norm(s): return (s or "").strip().lower()

    # expand preferred synonyms for ranges like "1 to 5"
    def expand_synonyms(p: str):
        p = (p or "").strip()
        if not p:
            return []
        syns = {p}
        syns.add(p.replace(" to ", "-"))
        syns.add(p.replace(" to ", " – "))
        syns.add(p.replace(" to ", "–"))
        syns.add(p.replace("-", " to "))
        syns.add(p.replace("–", " to "))
        syns = {" ".join(x.split()) for x in syns}
        return [x for x in syns if x]

    prefer_norm = norm(prefer)
    prefer_alts = [norm(x) for x in expand_synonyms(prefer)]

    roots, cur = [], dropdown_container
    for _ in range(8):
        if cur is None: break
        roots.append(cur)
        try: cur = cur.find_element(By.XPATH, "./..")
        except Exception: cur = None

    def find_native_select(root):
        try:
            sel = root.find_element(By.TAG_NAME, "select")
            return sel if sel.is_displayed() and sel.is_enabled() else None
        except Exception: return None

    def find_opener(root):
        Xs = [
            ".//*[(@role='combobox' and (self::input or self::div or self::button)) or self::input[@type='text']]",
            ".//*[@aria-haspopup='listbox']",
            ".//button[@aria-expanded or @aria-haspopup='listbox']",
            ".//div[@role='combobox']",
            ".//input[@role='combobox']",
        ]
        for xp in Xs:
            try:
                el = root.find_element(By.XPATH, xp)
                if el.is_displayed() and el.is_enabled():
                    return el, (el.get_attribute("role") or el.tag_name or "").lower()
            except Exception:
                continue
        return None, None

    def get_options(scoped_id=None):
        candidates, sels_scoped = [], []
        if scoped_id:
            sels_scoped = [
                f"#{scoped_id} [role='option']",
                f"ul#{scoped_id} li",
                f"div#{scoped_id} [role='option']",
            ]
        sels_global = [
            "ul[role='listbox'] li",
            "div[role='listbox'] [role='option']",
            "li[role='option']",
            "div[role='option']",
            ".artdeco-typeahead-results__list li",
            ".artdeco-list__item[role='option']",
        ]
        for sel in (sels_scoped or []) + sels_global:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    try:
                        if not el.is_displayed(): continue
                        if el.get_attribute("aria-disabled") == "true": continue
                        txt = (el.text or "").strip() or (el.get_attribute("aria-label") or "").strip()
                        if txt: candidates.append((el, txt))
                    except Exception: continue
            except Exception: continue
        return candidates

    def option_norm_text(t: str) -> str:
        return " ".join((t or "").strip().lower().split())

    def match_preferred(options):
        texts = [(el, option_norm_text(t), t) for el, t in options]
        for el, nt, raw in texts:
            if nt == prefer_norm or nt in prefer_alts:
                return el, raw
        for el, nt, raw in texts:
            if prefer_norm and prefer_norm in nt: return el, raw
            for alt in prefer_alts:
                if alt and alt in nt: return el, raw
        import re
        nums_pref = re.findall(r"\d+", prefer or "")
        if len(nums_pref) == 2:
            a, b = nums_pref[0], nums_pref[1]
            for el, nt, raw in texts:
                nums_opt = re.findall(r"\d+", raw)
                if len(nums_opt) >= 2 and nums_opt[0] == a and nums_opt[1] == b:
                    return el, raw
        return None, None

    for root in roots:
        # native <select>
        try:
            sel = find_native_select(root)
            if sel:
                _scroll_into_view(driver, sel)
                s = Select(sel); time.sleep(0.15)
                raw_opts = s.options
                opts = [o for o in raw_opts if (o.text or "").strip()]
                if prefer:
                    el, text = match_preferred([(o, o.text) for o in opts])
                    if el:
                        s.select_by_visible_text(text); log(f"Selected native '{text}'."); return True
                has_yes = any(option_norm_text(o.text) == "yes" for o in raw_opts)
                has_no  = any(option_norm_text(o.text) == "no"  for o in raw_opts)
                if has_yes and has_no:
                    target = "Yes" if prefer_norm in ("", "yes") else ("No" if prefer_norm == "no" else "Yes")
                    try: s.select_by_visible_text(target); log(f"Selected native yes/no → '{target}'."); return True
                    except Exception: pass
                try:
                    s.select_by_index(0); log(f"Selected native fallback '{opts[0].text.strip()}'."); return True
                except Exception: pass
        except Exception as e:
            log(f"Native select path failed: {type(e).__name__}: {e}")

        # ARIA combobox
        try:
            opener, role = find_opener(root)
        except StaleElementReferenceException:
            opener, role = None, None
        if not opener: continue

        _scroll_into_view(driver, opener)
        try: opener.click(); time.sleep(0.1)
        except Exception:
            try: opener.send_keys(Keys.SPACE); time.sleep(0.1)
            except Exception as e: log(f"Cannot open combobox: {type(e).__name__}: {e}"); continue

        try:
            if opener.tag_name.lower() == "input" or role == "combobox":
                try: opener.clear()
                except Exception:
                    opener.send_keys(Keys.CONTROL, "a"); opener.send_keys(Keys.DELETE)
                if prefer:
                    opener.send_keys(prefer); time.sleep(0.35)
        except Exception: pass

        listbox_attr = (opener.get_attribute("aria-controls") or "").strip()
        scoped_id = listbox_attr.split()[0] if listbox_attr else None

        try:
            WebDriverWait(driver, timeout).until(lambda d: len(get_options(scoped_id)) > 0)
        except Exception:
            try:
                opener.send_keys(Keys.ARROW_DOWN); opener.send_keys(Keys.ENTER)
                log("Selected via keyboard fallback (no listbox visible)."); return True
            except Exception as e:
                log(f"No listbox options appeared: {type(e).__name__}: {e}"); continue

        options = get_options(scoped_id)
        el, text = match_preferred(options)
        if el:
            try:
                el.click(); time.sleep(0.2)
                try: opener.click(); opener.send_keys(Keys.ENTER)
                except Exception: pass
                log(f"Selected combobox '{text}'."); return True
            except Exception as e:
                log(f"Clicking option failed: {type(e).__name__}: {e}")

        # fallback: pick first visible
        try:
            options[0][0].click(); time.sleep(0.2)
            try: opener.click(); opener.send_keys(Keys.ENTER)
            except Exception: pass
            log(f"Selected combobox fallback '{options[0][1]}'."); return True
        except Exception:
            pass

    return False

# --------------- application wizard ---------------

class EasyApplyWizard:
    def __init__(self, driver, timeout: int = 15):
        self.driver = driver
        self.wait   = WebDriverWait(driver, timeout)

    def _scroll_modal(self):
        box = self.driver.find_element(By.CSS_SELECTOR, "div.artdeco-modal__content")
        self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", box)

    def _js_click(self, el):
        self.driver.execute_script("arguments[0].click();", el)

    def _click(self, label: str) -> bool:
        try:
            btn = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, f'button[aria-label="{label}"]')))
            self._scroll_modal(); self._js_click(btn); return True
        except: return False

    def _click_by_text(self, text: str) -> bool:
        try:
            btn = self.wait.until(EC.element_to_be_clickable((By.XPATH, f"//button[normalize-space()='{text}']")))
            self._scroll_modal(); self._js_click(btn); return True
        except: return False

    def _click_primary_button(self) -> bool:
        try:
            btn = self.driver.find_element(By.CSS_SELECTOR, "button.artdeco-button--primary")
            self._scroll_modal(); self._js_click(btn); return True
        except: return False

    def _default_for(self, label: str, typ: str) -> str:
        ans = get_answer(label, typ)
        return "" if ans is None else str(ans)

    def _fill_modal(self):
        modal = self.driver.find_element(By.CSS_SELECTOR, "div.artdeco-modal__content")

        # -------- inputs (fill important even if not 'required') --------
        for inp in modal.find_elements(By.TAG_NAME, "input"):
            typ_attr  = (inp.get_attribute("type") or "text").lower()
            if typ_attr in ("checkbox", "radio", "hidden", "submit", "button", "image", "file"): 
                continue
            if inp.get_attribute("value"): 
                continue

            label     = _label_for_element(self.driver, inp) or inp.get_attribute("aria-label") or inp.get_attribute("placeholder") or ""
            is_required = (inp.get_attribute("aria-required") == "true" or inp.get_attribute("required"))
            if not is_required and not _is_important_label(label):
                # skip optional, non-important fields
                continue

            pattern   = inp.get_attribute("pattern") or ""
            inputmode = inp.get_attribute("inputmode") or ""

            # Special handling: address vs city/location
            if _is_address_line_label(label):
                # Always paste the full address text; do not convert to dropdown selection here.
                val = self._default_for(label, "text") or ""
                if val:
                    inp.clear(); inp.send_keys(val)
                    continue

            numeric_like   = _looks_numeric(label, pattern, inputmode)
            wants_decimal  = _wants_decimal(label, pattern)

            if numeric_like:
                typ_for_answer = "decimal" if wants_decimal else "number"
                val = self._default_for(label, typ_for_answer)
                if not val:
                    val = "2"

                if "enter a whole number between 0 and 99" in (label or "").lower():
                    val = _clamp_whole_between_0_99(val or "2")

                if wants_decimal:
                    val = _ensure_decimal_positive(val or "2.0")
                else:
                    try:
                        ival = int(float(val))
                        # allow 0 for current salary, else ensure >=1
                        if _is_salary_or_ctc_label(label) and "current" in label.lower():
                            ival = max(0, ival)
                        else:
                            ival = max(1, ival)
                        val = str(ival)
                    except Exception:
                        val = "2"

                inp.send_keys(val)
                continue

            # non-numeric text fields
            val = self._default_for(label, "text") or "2 years"
            inp.send_keys(val)

        # -------- textareas (fill important even if not 'required') --------
        for ta in modal.find_elements(By.TAG_NAME, "textarea"):
            if ta.get_attribute("value"):
                continue

            label = _label_for_element(self.driver, ta) or ta.get_attribute("aria-label") or ta.get_attribute("placeholder") or ""
            is_required = (ta.get_attribute("aria-required") == "true" or ta.get_attribute("required"))
            if not is_required and not _is_important_label(label):
                continue

            typ = "textarea"
            # Hiring manager message: use your exact text
            if _is_hiring_manager_message_label(label):
                val = get_answer("Your message to the hiring manager", typ)
            else:
                val = self._default_for(label, typ) or \
                      "I have 2 years of relevant experience and recently completed my B.Tech from Amrita Vishwa Vidyapeetham (Coimbatore)."
            ta.send_keys(val)

        # -------- radios — deterministic selection by label --------
        for rg in modal.find_elements(By.CSS_SELECTOR, "[role='radiogroup']"):
            try:
                qlabel = _label_for_element(self.driver, rg) or "Yes/No"
                prefer = get_answer(qlabel, "radio") or get_answer(qlabel, "dropdown") or "Yes"
                prefer_norm = _norm_text(str(prefer))
                opts = rg.find_elements(By.CSS_SELECTOR, "[role='radio'],input[type='radio']")
                chosen = None
                for o in opts:
                    try:
                        txt = (o.text or "").strip() or (o.get_attribute("aria-label") or "").strip()
                        if not txt:
                            oid = o.get_attribute("id") or ""
                            if oid:
                                try:
                                    lab = self.driver.find_element(By.CSS_SELECTOR, f"label[for='{oid}']").text.strip()
                                    if lab: txt = lab
                                except Exception: pass
                        if _norm_text(txt) == prefer_norm:
                            chosen = o; break
                    except Exception: continue
                if chosen is None and opts: chosen = opts[0]
                if chosen is not None: self._js_click(chosen)
            except Exception: pass

        # group-by-name radios
        radios = modal.find_elements(By.CSS_SELECTOR, "input[type='radio']")
        groups = {}
        for r in radios: groups.setdefault(r.get_attribute("name") or "", []).append(r)
        for _, grp in groups.items():
            try:
                container = grp[0].find_element(By.XPATH, "ancestor-or-self::*[contains(@role,'group') or self::fieldset][1]")
            except Exception:
                container = modal
            qlabel = _label_for_element(self.driver, container) or (grp[0].get_attribute("aria-label") or "")
            prefer = get_answer(qlabel, "radio") or get_answer(qlabel, "dropdown") or "Yes"
            prefer_norm = _norm_text(str(prefer))
            chosen = None
            for o in grp:
                try:
                    txt = (o.get_attribute("aria-label") or "").strip()
                    if not txt:
                        oid = o.get_attribute("id") or ""
                        if oid:
                            try:
                                lab = self.driver.find_element(By.CSS_SELECTOR, f"label[for='{oid}']").text.strip()
                                if lab: txt = lab
                            except Exception: pass
                    if not txt:
                        try: txt = o.find_element(By.XPATH, "./..").text.strip()
                        except Exception: pass
                    if _norm_text(txt) == prefer_norm:
                        chosen = o; break
                except Exception: continue
            if chosen is None and grp: chosen = grp[0]
            if chosen is not None: self._js_click(chosen)

        # -------- dropdowns (skip true address lines to avoid overwriting typed address) --------
        modal = self.driver.find_element(By.CSS_SELECTOR, "div.artdeco-modal__content")
        dropdowns = modal.find_elements(By.XPATH, ".//select | .//*[@role='combobox' or @aria-haspopup='listbox']")
        for dd in dropdowns:
            try:
                label = _label_for_element(self.driver, dd)
                if _is_address_line_label(label) and not _is_city_or_location_label(label):
                    # Do NOT treat address line like a dropdown; keep the typed address intact.
                    continue

                prefer = get_answer(label, "dropdown")
                if prefer and _norm_text(str(prefer)) in {"n/a", "na", "not applicable", "not-applicable"}:
                    prefer = None
                if not prefer:
                    for key, val in _DROPDOWN_DEFAULTS.items():
                        if key in (label or "").lower():
                            prefer = val; break
                if not prefer:
                    # For city/location pickers with no specific preference, bias towards "Guntur"
                    if _is_city_or_location_label(label):
                        prefer = "Guntur"
                    else:
                        prefer = "Yes"

                choose_dropdown(self.driver, dd, prefer=str(prefer))
            except Exception as _e:
                print("[dropdown-fail]", _exc_name(_e), _e)

    def run(self) -> str:
        for _ in range(10):
            try: self._fill_modal()
            except Exception: pass
            if self._click("Submit application"): return "submitted"
            elif self._click("Review your application"): continue
            elif self._click("Continue to next step"): continue
            elif self._click("Next") or self._click_by_text("Next") or self._click_primary_button(): continue
            else: break
        return "stopped"

# --------------- main driver wrapper ---------------

class Linkedin:
    def __init__(self):
        utils.prYellow("🤖  Easy-Apply bot starting …")

        opts = webdriver.ChromeOptions()
        opts.add_argument("--disable-gpu")
        opts.add_argument("--disable-software-rasterizer")
        opts.add_argument("--enable-unsafe-swiftshader")

        # Selenium Manager (no hard-coded driver path)
        self.driver = webdriver.Chrome(options=opts)

        # Seen IDs persistence
        self.seen_ids = set()
        self._load_seen_ids()

        self.cookies_path = os.path.join("cookies", self._md5(config.email) + ".pkl")
        self.driver.get("https://www.linkedin.com")
        self._load_cookies()
        if not self._is_logged_in():
            self._login(); self._save_cookies()

        self._main_loop()

    @staticmethod
    def _md5(s: str) -> str:
        import hashlib as _hashlib
        return _hashlib.md5(s.encode()).hexdigest()

    # --- seen ids ---
    def _load_seen_ids(self):
        if not getattr(config, "PERSIST_SEEN_IDS", True): return
        path = getattr(config, "SEEN_IDS_FILE", "data/seen_job_ids.txt")
        try:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        jid = line.strip()
                        if jid: self.seen_ids.add(jid)
        except Exception: pass

    def _mark_seen(self, job_id: str):
        self.seen_ids.add(job_id)
        if not getattr(config, "PERSIST_SEEN_IDS", True): return
        os.makedirs("data", exist_ok=True)
        path = getattr(config, "SEEN_IDS_FILE", "data/seen_job_ids.txt")
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(job_id + "\n")
        except Exception: pass

    # --- cookies / login ---
    def _load_cookies(self):
        if os.path.exists(self.cookies_path):
            with open(self.cookies_path, "rb") as fh:
                for ck in pickle.load(fh):
                    try: self.driver.add_cookie(ck)
                    except Exception: pass

    def _save_cookies(self):
        os.makedirs("cookies", exist_ok=True)
        with open(self.cookies_path, "wb") as fh:
            pickle.dump(self.driver.get_cookies(), fh)

    def _is_logged_in(self) -> bool:
        self.driver.get("https://www.linkedin.com/feed")
        return "feed" in self.driver.current_url and "login" not in self.driver.current_url

    def _login(self):
        self.driver.get("https://www.linkedin.com/login")
        utils.prYellow("🔄  Logging in …")
        self.driver.find_element(By.ID, "username").send_keys(config.email)
        self.driver.find_element(By.ID, "password").send_keys(config.password)
        self.driver.find_element(By.XPATH, "//button[@type='submit']").click()
        time.sleep(30)

    # --- core sweep (search live from preferences, loop forever) ---
    def _main_loop(self):
        total_seen = total_applied = 0

        def sweep_once():
            nonlocal total_seen, total_applied

            urls = utils.build_search_urls(
                getattr(config, "SEARCH_KEYWORDS", ["data analyst"]),
                getattr(config, "SEARCH_LOCATIONS", ["Bengaluru, Karnataka, India"]),
                getattr(config, "DATE_POSTED", "any"),
            )

            for search_url in urls:
                utils.prYellow(f"\n🔎  {search_url}")

                page_size = getattr(config, "JOBS_PER_PAGE", getattr(constants, "jobsPerPage", 25))
                page = 0
                seen_this_search = set()

                while True:
                    url = f"{search_url}&start={page*page_size}"
                    self.driver.get(url)
                    time.sleep(random.uniform(1, getattr(config, "BOT_SPEED_SECONDS", getattr(constants, "botSpeed", 2.0))))

                    offers = self.driver.find_elements(By.XPATH, "//li[@data-occludable-job-id]")
                    ids = []
                    for o in offers:
                        try:
                            jid = o.get_attribute("data-occludable-job-id").split(":")[-1]
                            if jid: ids.append(jid)
                        except Exception: continue

                    new_ids = [j for j in ids if j not in seen_this_search]
                    if not new_ids:
                        break
                    for j in new_ids: seen_this_search.add(j)

                    for job_id in new_ids:
                        if job_id in self.seen_ids:
                            continue
                        total_seen += 1
                        job_view = f"https://www.linkedin.com/jobs/view/{job_id}"
                        self.driver.get(job_view)
                        time.sleep(random.uniform(1, getattr(config, "BOT_SPEED_SECONDS", getattr(constants, "botSpeed", 2.0))))

                        header = self._job_header(total_seen)
                        btn    = self._easy_apply_btn()

                        self._mark_seen(job_id)

                        if not btn:
                            utils.writeResults(f"{header} | 🥳 Already applied or no Easy Apply | {job_view}")
                            continue
                        if not self._safe_click(btn):
                            utils.writeResults(f"{header} | 🥵 Cannot click Easy-Apply | {job_view}")
                            continue

                        time.sleep(1)
                        self._choose_resume()
                        wizard = EasyApplyWizard(self.driver)
                        result = wizard.run()
                        if result == "submitted":
                            total_applied += 1
                            utils.writeResults(f"{header} | 🥳 Applied | {job_view}")
                        else:
                            utils.writeResults(f"{header} | 🥵 Stopped – extra Qs | {job_view}")

                    page += 1

            utils.prYellow(f"==> Applied {total_applied}/{total_seen} so far.")

        if getattr(config, "RUN_FOREVER", True):
            try:
                while True:
                    sweep_once()
                    wait_min = max(1, int(getattr(config, "SWEEP_INTERVAL_MINUTES", 10)))
                    utils.prYellow(f"⏳ Sleeping {wait_min} min before next sweep (Ctrl+C to stop)…")
                    time.sleep(wait_min * 60)
            except KeyboardInterrupt:
                utils.prYellow("🛑 Stopping on user request (Ctrl+C).")
                utils.donate(self)
        else:
            sweep_once()
            utils.donate(self)

    # --- job helpers ---
    def _job_header(self, n: int) -> str:
        title   = self._txt("h1")
        company = self._txt("a[href*='company']")
        loc     = self._txt("span.jobs-unified-top-card_bullet")
        return f"{n} | {title} | {company} | {loc}"

    def _txt(self, css: str) -> str:
        try: return self.driver.find_element(By.CSS_SELECTOR, css).text.strip()
        except Exception: return ""

    def _easy_apply_btn(self):
        try:
            return self.driver.find_element(
                By.CSS_SELECTOR,
                "button.jobs-apply-button:not(.artdeco-button--disabled)"
            )
        except Exception: return None

    def _safe_click(self, el) -> bool:
        try:
            self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            try: el.click()
            except ElementNotInteractableException:
                self.driver.execute_script("arguments[0].click();", el)
            return True
        except Exception: return False

    def _choose_resume(self):
        try:
            modal = self.driver.find_element(By.CSS_SELECTOR, "div.artdeco-modal__content")
            pdfs = modal.find_elements(By.CSS_SELECTOR, "div.ui-attachment--pdf")
            if pdfs:
                idx = max(1, int(getattr(config, "preferredCv", 1))) - 1
                pdfs[min(len(pdfs)-1, idx)].click()
        except Exception: pass


if __name__ == "__main__":
    t0 = time.time()
    Linkedin()
    utils.prYellow(f"\nFinished in {round((time.time()-t0)/60,1)} min")
