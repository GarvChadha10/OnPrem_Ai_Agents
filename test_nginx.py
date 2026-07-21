import urllib.request
import json

req = urllib.request.Request("http://localhost/api/auth/login", data=json.dumps({"username": "frank.lee", "password": "Frank@2024"}).encode(), headers={"Content-Type": "application/json"})
resp = urllib.request.urlopen(req)
token = json.loads(resp.read())["token"]

req2 = urllib.request.Request("http://localhost/api/portal/my-tickets", headers={"Authorization": f"Bearer {token}"})
resp2 = urllib.request.urlopen(req2)
print("STATUS:", resp2.status)
print("BODY:", resp2.read().decode())
