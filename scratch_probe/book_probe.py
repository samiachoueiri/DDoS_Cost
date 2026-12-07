import requests, datetime, json, uuid
B="http://172.30.0.30"; s=requests.Session()
s.get(B+"/index.php/booking"); tok=s.cookies.get("csrf_cookie")
d=(datetime.date(2027,3,1)).isoformat()
r=s.post(B+"/index.php/booking/get_available_hours", data={"csrf_token":tok,"provider_id":"2","service_id":"1","selected_date":d,"manage_mode":"false"})
hrs=r.json(); print("hours", r.status_code, hrs[:5], len(hrs))
st=datetime.datetime.fromisoformat(f"{d} {hrs[0]}"); en=st+datetime.timedelta(minutes=30)
pd={"post_data[appointment][start_datetime]":st.strftime("%Y-%m-%d %H:%M:%S"),"post_data[appointment][end_datetime]":en.strftime("%Y-%m-%d %H:%M:%S"),
    "post_data[appointment][id_users_provider]":"2","post_data[appointment][id_services]":"1","post_data[appointment][notes]":"",
    "post_data[customer][first_name]":"Test","post_data[customer][last_name]":"User","post_data[customer][email]":f"u{uuid.uuid4().hex[:8]}@book.tb",
    "post_data[customer][phone_number]":"8035550100","post_data[manage_mode]":"false","csrf_token":tok}
r=s.post(B+"/index.php/booking/register", data=pd); print("register", r.status_code, r.text[:200])
h=r.json().get("appointment_hash"); c=s.get(B+f"/index.php/booking_confirmation/of/{h}"); print("confirm", c.status_code, "registered" in c.text.lower() or "confirm" in c.text.lower())
