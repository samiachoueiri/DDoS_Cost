import re, requests, json
from bs4 import BeautifulSoup
B="http://172.30.0.10"; s=requests.Session()
h=s.get(B+"/index.php").text; tok=re.search(r'"static_token":"(\w+)"', h).group(1)
for q in ["hummingbird","mug","t-shirt"]:
    t=s.get(B+"/index.php", params={"controller":"search","s":q}).text
    print(q, t.count("product-miniature"), len(set(re.findall(r'data-id-product="(\d+)"', t))))
r=s.post(B+"/index.php?controller=cart", data={"token":tok,"id_product":"1","id_customization":"0","group[1]":"1","group[2]":"8","qty":"1","add":"1","action":"update","ajax":"1"})
print("addcart", r.status_code, r.text[:200])
o=s.get(B+"/index.php?controller=order"); soup=BeautifulSoup(o.text,"html.parser")
for f in soup.find_all("form"):
    ins=[(i.get("name"),i.get("type"),i.get("value")) for i in f.find_all(["input","select","button"]) if i.get("name")]
    print("FORM", f.get("id"), f.get("action"), ins[:25])
