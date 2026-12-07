"""Scripted user tasks for the three workload profiles.

Each task is a short sequence of HTTP steps that mirrors what a user does. A step fails if the
request times out, the connection fails, the status is >= 400, or the expected content is
missing. The first failing step ends the attempt (see driver.py for the retry policy).

Profiles (one app each):
  shop : PrestaShop 8.1.7  - home -> search -> product -> add to cart -> guest details -> address
                             -> delivery -> pay (cheque) -> order confirmation         (DB writes)
  lms  : Moodle 4.5        - login -> course page -> open submission -> upload 200 KB file -> save
                             -> start quiz -> submit 5 answers                       (sessions, upload, DB)
  book : Easy!Appointments 1.5.1 - booking page -> available hours -> register -> confirmation (DB)
"""
import datetime
import random
import re
import time
import uuid

import requests
from bs4 import BeautifulSoup

REQ_TIMEOUT = 10.0    # s per request: the ~10 s limit for keeping a user's attention (Miller 1968)
ATTEMPT_LIMIT = 30.0  # s per attempt: scripted user gives up the attempt after this (ASSUMPTION)


class StepError(Exception):
    def __init__(self, step, kind, detail=""):
        super().__init__(f"{step}:{kind}:{detail}")
        self.step, self.kind, self.detail = step, kind, detail


class Client:
    """requests.Session wrapper that times every request and classifies failures."""

    def __init__(self, base):
        self.base = base
        self.s = requests.Session()
        self.n_req = 0
        self.t0 = time.time()

    def req(self, step, method, path, expect=None, **kw):
        self.n_req += 1
        left = ATTEMPT_LIMIT - (time.time() - self.t0)
        if left <= 0:
            raise StepError(step, "attempt_limit", "")
        kw.setdefault("timeout", min(REQ_TIMEOUT, left))
        try:
            r = self.s.request(method, self.base + path, **kw)
        except requests.exceptions.Timeout as e:
            raise StepError(step, "timeout", type(e).__name__)
        except requests.exceptions.ConnectionError as e:
            raise StepError(step, "conn_error", type(e).__name__)
        except requests.exceptions.RequestException as e:
            raise StepError(step, "other", type(e).__name__)
        if r.status_code >= 500:
            raise StepError(step, "http_5xx", str(r.status_code))
        if r.status_code >= 400:
            raise StepError(step, "http_4xx", str(r.status_code))
        if expect is not None and not expect(r):
            raise StepError(step, "content", "")
        return r


# ----------------------------------------------------------------------------- shop
SHOP = "http://172.30.0.10"
SHOP_TERMS = ["mug", "t-shirt", "notebook", "poster", "cushion", "sweater"]
# physical, non-customizable demo products (12-14 are virtual: no delivery step; 19 needs customization)
SHOP_PRODUCTS = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 17, 18]
US, SC = "21", "43"  # PrestaShop ids: United States, South Carolina (checked in DB)


def task_shop(rng: random.Random):
    c = Client(SHOP)
    h = c.req("home", "GET", "/", expect=lambda r: '"static_token"' in r.text).text
    tok = re.search(r'"static_token":"(\w+)"', h).group(1)
    c.req("search", "GET", "/search", params={"controller": "search", "s": rng.choice(SHOP_TERMS)},
          expect=lambda r: "Search results" in r.text)
    pid = str(rng.choice(SHOP_PRODUCTS))
    c.req("product", "GET", "/index.php", params={"id_product": pid, "controller": "product"},
          expect=lambda r: "add-to-cart" in r.text)
    c.req("add_to_cart", "POST", "/cart",
          data={"token": tok, "id_product": pid, "id_customization": "0", "qty": "1", "add": "1",
                "action": "update", "ajax": "1"},
          expect=lambda r: '"success":true' in r.text)
    email = f"g{uuid.UUID(int=rng.getrandbits(128)).hex[:12]}@shop.tb"
    r = c.req("checkout_personal", "POST", "/order",
              data={"id_gender": "1", "firstname": "Test", "lastname": "Buyer", "email": email,
                    "password": "", "customer_privacy": "1", "psgdpr": "1", "submitCreate": "1",
                    "continue": "1"},
              expect=lambda r: 'name="submitAddress"' in r.text)
    atok = re.search(r'name="token"\s+value="(\w+)"', r.text).group(1)
    r = c.req("checkout_address", "POST", "/order?id_address=0",
              data={"back": "", "token": atok, "firstname": "Test", "lastname": "Buyer",
                    "address1": "1 Main St", "city": "Columbia", "id_state": SC, "postcode": "29201",
                    "id_country": US, "phone": "", "saveAddress": "delivery", "use_same_address": "1",
                    "submitAddress": "1", "confirm-addresses": "1"},
              expect=lambda r: "delivery_option[" in r.text)
    m = re.search(r'name="(delivery_option\[\d+\])"[^>]*value="([^"]+)"', r.text) or \
        re.search(r'value="([^"]+)"[^>]*name="(delivery_option\[\d+\])"', r.text)
    name, val = (m.group(1), m.group(2)) if m.group(1).startswith("delivery") else (m.group(2), m.group(1))
    c.req("checkout_delivery", "POST", "/order",
          data={name: val, "delivery_message": "", "confirmDeliveryOption": "1"},
          expect=lambda r: "ps_checkpayment" in r.text)
    c.req("pay", "POST", "/module/ps_checkpayment/validation",
          data={"conditions_to_approve[terms-and-conditions]": "1"},
          expect=lambda r: "order-confirmation" in r.url)
    return c.n_req


# ----------------------------------------------------------------------------- lms
LMS = "http://172.30.0.20"
LMS_ASSIGN_CMID, LMS_QUIZ_CMID, LMS_UPLOAD_REPO = "1", "2", "5"  # from seed (checked in DB)
UPLOAD_KB = 200


def task_lms(rng: random.Random):
    c = Client(LMS)
    user = f"student{rng.randint(1, 200):03d}"
    t = c.req("login_page", "GET", "/login/index.php", expect=lambda r: "logintoken" in r.text).text
    lt = re.search(r'name="logintoken" value="(\w+)"', t).group(1)
    r = c.req("login", "POST", "/login/index.php",
              data={"username": user, "password": "Student#2026", "logintoken": lt},
              expect=lambda r: '"sesskey":"' in r.text and "/login/" not in r.url)
    sk = re.search(r'"sesskey":"(\w+)"', r.text).group(1)
    c.req("course", "GET", "/course/view.php", params={"name": "TB101"},
          expect=lambda r: "Upload Assignment" in r.text)
    e = c.req("open_submission", "GET", "/mod/assign/view.php",
              params={"id": LMS_ASSIGN_CMID, "action": "editsubmission"},
              expect=lambda r: "files_filemanager" in r.text)
    mform = BeautifulSoup(e.text, "html.parser").find("input", {"name": "files_filemanager"}).find_parent("form")
    form = {i["name"]: i.get("value", "") for i in mform.find_all("input") if i.get("name")}
    form = {k: v for k, v in form.items() if k in ("lastmodified", "id", "userid", "action", "sesskey",
            "_qf__mod_assign_submission_form", "mform_isexpanded_id_submissionheader",
            "files_filemanager", "submitbutton")}
    ctx = re.search(r'"contextid":(\d+)', e.text).group(1)
    payload = b"%PDF-1.4\n" + rng.randbytes(UPLOAD_KB * 1024)
    c.req("upload_file", "POST", "/repository/repository_ajax.php", params={"action": "upload"},
          data={"sesskey": sk, "repo_id": LMS_UPLOAD_REPO, "itemid": form["files_filemanager"],
                "author": user, "savepath": "/", "title": "report.pdf", "ctx_id": ctx, "overwrite": "1"},
          files={"repo_upload_file": ("report.pdf", payload, "application/pdf")},
          expect=lambda r: '"file":"report.pdf"' in r.text)
    c.req("save_submission", "POST", "/mod/assign/view.php", data=form,
          expect=lambda r: "action=view" in r.url)
    st = c.req("start_quiz", "POST", "/mod/quiz/startattempt.php",
               data={"cmid": LMS_QUIZ_CMID, "sesskey": sk},
               expect=lambda r: "attempt.php" in r.url and 'id="responseform"' in r.text)
    qform = BeautifulSoup(st.text, "html.parser").find("form", id="responseform")
    hidden = {i["name"]: i.get("value", "") for i in qform.find_all("input", {"type": "hidden"}) if i.get("name")}
    answers = {n: str(rng.randint(0, 3)) for n in set(re.findall(r'name="(q\d+:\d+_answer)"', st.text))}
    data = {**hidden, **answers, "finishattempt": "1", "timeup": "0", "nextpage": "-1"}
    c.req("submit_quiz", "POST", "/mod/quiz/processattempt.php", data=data,
          expect=lambda r: "review.php" in r.url)
    return c.n_req


# ----------------------------------------------------------------------------- book
BOOK = "http://172.30.0.30"
# 24 providers (ids 2,4..26) each linked to the single service; the workload spreads bookings
# across them so a run's writes cannot exhaust the finite calendar (fixes a baseline-failure
# confound where one provider's ~900 slots were filled within a single run). See apps/book/seed.sh.
BOOK_PROVIDERS = ["2"] + [str(i) for i in range(4, 27)]
BOOK_SERVICE = "1"
BOOK_HORIZON_DAYS = 80  # app setting future_booking_limit = 90 days; book 2..81 days ahead


def task_book(rng: random.Random):
    c = Client(BOOK)
    c.req("booking_page", "GET", "/index.php/booking", expect=lambda r: "book-appointment" in r.text or "wizard" in r.text)
    tok = c.s.cookies.get("csrf_cookie")
    prov = rng.choice(BOOK_PROVIDERS)
    hours = []
    for _ in range(5):  # a user tries up to 5 dates to find a free slot
        d = datetime.date.today() + datetime.timedelta(days=2 + rng.randrange(0, BOOK_HORIZON_DAYS))
        if d.weekday() >= 5:
            continue
        hours = c.req("available_hours", "POST", "/index.php/booking/get_available_hours",
                      data={"csrf_token": tok, "provider_id": prov, "service_id": BOOK_SERVICE,
                            "selected_date": d.isoformat(), "manage_mode": "false"},
                      expect=lambda r: r.text.strip().startswith("[")).json()
        if hours:
            break
    if not hours:
        raise StepError("available_hours", "content", "no free slot")
    st = datetime.datetime.fromisoformat(f"{d.isoformat()} {rng.choice(hours)}")
    en = st + datetime.timedelta(minutes=30)
    r = c.req("register", "POST", "/index.php/booking/register",
              data={"post_data[appointment][start_datetime]": st.strftime("%Y-%m-%d %H:%M:%S"),
                    "post_data[appointment][end_datetime]": en.strftime("%Y-%m-%d %H:%M:%S"),
                    "post_data[appointment][id_users_provider]": prov,
                    "post_data[appointment][id_services]": BOOK_SERVICE,
                    "post_data[appointment][notes]": "",
                    "post_data[customer][first_name]": "Test", "post_data[customer][last_name]": "User",
                    "post_data[customer][email]": f"u{uuid.UUID(int=rng.getrandbits(128)).hex[:12]}@book.tb",
                    "post_data[customer][phone_number]": "8035550100",
                    "post_data[manage_mode]": "false", "csrf_token": tok},
              expect=lambda r: "appointment_hash" in r.text)
    c.req("confirmation", "GET", f"/index.php/booking_confirmation/of/{r.json()['appointment_hash']}")
    return c.n_req


TASKS = {"shop": task_shop, "lms": task_lms, "book": task_book}
