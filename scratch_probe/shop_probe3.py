import re, requests, uuid
from bs4 import BeautifulSoup
B="http://172.30.0.10"; s=requests.Session()
h=s.get(B+"/").text; tok=re.search(r'"static_token":"(\w+)"', h).group(1)
s.post(B+"/cart", data={"token":tok,"id_product":"6","id_customization":"0","qty":"1","add":"1","action":"update","ajax":"1"})
def forms(html):
    soup=BeautifulSoup(html,"html.parser")
    for f in soup.find_all("form"):
        if f.get("id") in (None,) and "search" in (f.get("action") or ""): continue
        ins=[(i.get("name"),i.get("type"),i.get("value")) for i in f.find_all(["input","select","button","textarea"]) if i.get("name")]
        print("  FORM", f.get("id"), f.get("action"), ins[:30])
email=f"g{uuid.uuid4().hex[:8]}@shop.tb"
r=s.post(B+"/order", data={"id_gender":"1","firstname":"Test","lastname":"Buyer","email":email,"password":"","customer_privacy":"1","psgdpr":"1","submitCreate":"1","continue":"1"})
print("after personal:", r.status_code); forms(r.text)
soup=BeautifulSoup(r.text,"html.parser"); af=soup.find("input",{"name":"submitAddress"}).find_parent("form")
atok=af.find("input",{"name":"token"})["value"]
cty=af.find("select",{"name":"id_country"}); st=af.find("select",{"name":"id_state"})
cid="21"; sid="43"
print("country",cid,"state",sid)
r=s.post(B+"/order?id_address=0", data={"back":"","token":atok,"firstname":"Test","lastname":"Buyer","address1":"1 Main St","city":"Columbia","id_state":sid,"postcode":"29201","id_country":cid,"phone":"","saveAddress":"delivery","use_same_address":"1","submitAddress":"1","confirm-addresses":"1"})
print("after address:", r.status_code); forms(r.text)

for f in BeautifulSoup(r.text,"html.parser").select(".help-block, .alert-danger"): print("  ERR", f.get_text(" ",strip=True)[:200])
soup=BeautifulSoup(r.text,"html.parser"); dopt=soup.find("input",{"name":re.compile(r"delivery_option\[")})
r=s.post(B+"/order", data={dopt["name"]:dopt["value"],"delivery_message":"","confirmDeliveryOption":"1"})
print("after delivery:", r.status_code)
soup=BeautifulSoup(r.text,"html.parser")
for inp in soup.select("input[name=payment-option]"): print("  PAYOPT", inp.get("id"), inp.get("data-module-name"))
for f in soup.select("form"):
    if f.get("action") and "validation" in f.get("action"): print("  PAYFORM", f.get("action"), [(i.get("name"),i.get("value")) for i in f.find_all("input")])
print("  TOS", [i.get("name") for i in soup.select("input[type=checkbox]")])
r=s.post(B+"/module/ps_checkpayment/validation", data={"conditions_to_approve[terms-and-conditions]":"1"}, allow_redirects=True)
print("after pay:", r.status_code, r.url[:120], "order-confirmation" in r.url)
