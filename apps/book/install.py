"""Run Easy!Appointments' first-time installation (normally a web wizard) from inside tb_edge."""
import re, sys, requests
BASE = "http://172.30.0.30"
s = requests.Session()
page = s.get(f"{BASE}/index.php/installation", timeout=30).text
m = re.search(r'csrf_token\s*[:=]\s*["\']([0-9a-f]+)["\']', page) or re.search(r'name="csrf_token"\s+value="([^"]+)"', page)
tok_name = "csrf_token"
data = {
    "admin[first_name]": "Admin", "admin[last_name]": "TB", "admin[email]": "admin@book.tb",
    "admin[phone_number]": "0000000000", "admin[username]": "administrator", "admin[password]": "tbadmin123",
    "admin[language]": "english",
    "company[company_name]": "TB Booking", "company[company_email]": "info@book.tb", "company[company_link]": "http://172.30.0.30",
}
# CodeIgniter CSRF: token = value of csrf_cookie, posted as field csrf_token
data[tok_name] = s.cookies.get("csrf_cookie") or (m.group(1) if m else "")
r = s.post(f"{BASE}/index.php/installation/perform", data=data, timeout=120)
print("csrf token:", bool(data[tok_name]), "| status:", r.status_code, "|", r.text[:300])
home = s.get(f"{BASE}/", timeout=30, allow_redirects=False)
print("GET / ->", home.status_code, home.headers.get("Location"))
sys.exit(0 if home.status_code == 200 else 1)
