import re, requests, random
from bs4 import BeautifulSoup
B="http://172.30.0.20"; s=requests.Session(); REPO="5"
t=s.get(B+"/login/index.php").text; lt=re.search(r'name="logintoken" value="(\w+)"', t).group(1)
r=s.post(B+"/login/index.php", data={"username":"student007","password":"Student#2026","logintoken":lt})
sk=re.search(r'"sesskey":"(\w+)"', r.text); print("login", r.status_code, r.url, "sesskey", bool(sk)); sk=sk.group(1)
c=s.get(B+"/course/view.php", params={"name":"TB101"} ); print("course", c.status_code, "Upload Assignment" in c.text, "Short Quiz" in c.text)
e=s.get(B+"/mod/assign/view.php", params={"id":1,"action":"editsubmission"}); soup=BeautifulSoup(e.text,"html.parser")
f=soup.find("form",{"class":re.compile("mform")}); print("editsub", e.status_code, [(i.get("name"),i.get("value")) for i in f.find_all("input")] if f else None)
print("fm options:", re.findall(r'"itemid":(\d+)', e.text)[:3], re.findall(r'"upload":\{"id":"?(\d+)', e.text)[:2], re.findall(r'"contextid":(\d+)', e.text)[:2])
form={i.get("name"):i.get("value") for i in f.find_all("input") if i.get("name") and i.get("name")!="cancel"}
itemid=form["files_filemanager"]; ctx=re.findall(r'"contextid":(\d+)', e.text)[0]
up=s.post(B+"/repository/repository_ajax.php", params={"action":"upload"}, data={"sesskey":sk,"repo_id":REPO,"itemid":itemid,"author":"student","savepath":"/","title":"report.pdf","ctx_id":ctx,"overwrite":"1"},
          files={"repo_upload_file":("report.pdf", b"%PDF-1.4\n"+bytes(random.getrandbits(8) for _ in range(200*1024)), "application/pdf")})
print("upload", up.status_code, up.text[:150])
sv=s.post(B+"/mod/assign/view.php", data=form); print("save", sv.status_code, sv.url, "Submitted for grading" in sv.text or "submissionstatussubmitted" in sv.text)
st=s.post(B+"/mod/quiz/startattempt.php", data={"cmid":"2","sesskey":sk}); print("startattempt", st.status_code, st.url)
soup=BeautifulSoup(st.text,"html.parser"); qf=soup.find("form",id="responseform")
data={i.get("name"):i.get("value") for i in qf.find_all("input") if i.get("type") in ("hidden",) and i.get("name")}
for name in sorted({i.get("name") for i in qf.find_all("input",{"type":"radio"}) if i.get("name","").endswith("_answer")}): data[name]="0"
data.update({"finishattempt":"1","timeup":"0","nextpage":"-1"})
fin=s.post(B+"/mod/quiz/processattempt.php", data=data); print("finish", fin.status_code, fin.url)
