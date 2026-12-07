import re, requests
from bs4 import BeautifulSoup
B="http://172.30.0.10"; s=requests.Session()
h=s.get(B+"/index.php").text
print("static_token:", re.search(r'"static_token":"(\w+)"', h).group(1) if re.search(r'"static_token":"(\w+)"', h) else None)
sr=s.get(B+"/index.php?controller=search&s=shirt"); print("search", sr.status_code, len(re.findall(r'data-id-product="(\d+)"', sr.text)))
p=s.get(B+"/index.php?id_product=1&controller=product"); soup=BeautifulSoup(p.text,"html.parser")
f=soup.find("form", id="add-to-cart-or-refresh"); print("addform action:", f.get("action") if f else None, [(i.get("name"),i.get("value")) for i in f.find_all("input")][:8] if f else None)
