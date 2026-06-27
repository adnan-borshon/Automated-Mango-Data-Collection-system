import time,os,csv,requests,threading,gspread
from oauth2client.service_account import ServiceAccountCredentials
from datetime import datetime
from flask import Flask,request

#----------------CONFIG----------------
TOKEN="8975053145:AAFx_UbbsHcvZ9W7D0tz19tPC7dytauHT80"
CHAT_ID="1754575653"

FILE="/home/admin/mango_dataset.csv"
STATE_FILE="state.txt"
INTERVAL=3*3600

# NEW: counter persistence file
COUNTER_FILE="/home/admin/counter.txt"

# Google Sheets Config
SHEET_NAME="Mango_Dataset"
CRED_FILE="/home/admin/credentials.json"

#----------------GOOGLE SHEETS SETUP----------------
def get_sheet():
 try:
  scope=["https://spreadsheets.google.com/feeds","https://www.googleapis.com/auth/drive"]
  creds=ServiceAccountCredentials.from_json_keyfile_name(CRED_FILE,scope)
  client=gspread.authorize(creds)
  return client.open(SHEET_NAME).sheet1
 except Exception as e:
  print("GSPREAD ERROR:",e)
  return None

#----------------FLASK SERVER----------------
app=Flask(__name__)
latest={"t":None,"h":None,"m":None}

@app.route('/data',methods=['POST'])
def data():
 global latest
 try:
  t=request.form.get("temp")
  h=request.form.get("hum")
  m=request.form.get("mq")
  if not t or not h or not m:return "BAD DATA",400
  latest["t"]=t
  latest["h"]=h
  latest["m"]=m
  return "OK"
 except:return "ERROR",500

def run_server():app.run(host="0.0.0.0",port=5000)

#----------------TELEGRAM----------------
def send_alert(msg):
 try:requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",json={"chat_id":CHAT_ID,"text":msg},timeout=5)
 except:pass

#----------------STATE----------------
def save_last_run(ts):
 try:
  with open(STATE_FILE,"w") as f:f.write(str(ts))
 except:pass

def load_last_run():
 if os.path.exists(STATE_FILE):
  try:
   with open(STATE_FILE) as f:return float(f.read())
  except:pass
 return None

def get_sensor_data():
 t,h,m=latest["t"],latest["h"],latest["m"]
 if t and h and m:return t,h,m
 return None,None,None

def init_csv():
 if not os.path.exists(FILE):
  with open(FILE,'w',newline='') as f:
   csv.writer(f).writerow(['Timestamp','ID','Image_Name','Target','Temperature','Humidity','MQ135'])

# NEW LOGIC: Check if Google Sheet only has headers
def is_sheet_empty(sheet):
 if not sheet:return False
 try:return len(sheet.get_all_values())<=1
 except:return False

#----------------NEW: COUNTER SAVE/LOAD----------------
def save_counter(day,data_num):
 try:
  with open(COUNTER_FILE,"w") as f:
   f.write(f"{day},{data_num}")
 except:pass

def load_counter():
 if os.path.exists(COUNTER_FILE):
  try:
   with open(COUNTER_FILE) as f:
    d,n=f.read().split(",")
    return int(d),int(n)
  except:pass
 return 1,1

#----------------MAIN SYSTEM----------------
def main():
 send_alert("✅ Mango System Started (G-Sheets Master)")
 init_csv()
 sheet=get_sheet()
 if not sheet:send_alert("⚠️ Google Sheets connection failed. Check credentials!")

 last_run=load_last_run()
 now=time.time()

 # FIXED: load previous counter instead of resetting
 day,data_num=load_counter()

 # The brain now relies entirely on the Google Sheet status
 if is_sheet_empty(sheet):
  send_alert("🆕 Google Sheet is empty. Skipping wait.")
 elif last_run:
  elapsed=now-last_run
  if elapsed<INTERVAL:
   wait=INTERVAL-elapsed
   send_alert(f"⏳ Resuming... waiting {int(wait)} sec")
   time.sleep(wait)
  else:send_alert("⚡ Outage > interval, running immediately")
 else:send_alert("🆕 First run")

 send_alert("⏳ Waiting for first ESP32 data...")
 while True:
  t,h,m=get_sensor_data()
  if t and h and m:break
  time.sleep(2)

 send_alert("✅ Data received, system starting")
 last_saved_time=0

 while True:
  t,h,m=get_sensor_data()
  now=time.time()

  if t and h and m:
   if(now-last_saved_time)>=INTERVAL:
    now_str=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    id_name=f"day {day} data {data_num}"
    img_name=f"day_{day}_image_{data_num}.jpg"
    
    sheet=get_sheet() 
    rows_to_upload=[]

    try:
     with open(FILE,'a',newline='') as f:
      w=csv.writer(f)
      for i in range(1,6):
       row=[now_str,id_name,img_name,f"Mango_{i}",t,h,m]
       w.writerow(row)
       rows_to_upload.append(row)

     if sheet:
      for row in rows_to_upload:sheet.append_row(row)
      send_alert(f"✅ DATA SAVED TO PI & GOOGLE SHEETS\n{id_name}")
     else:
      send_alert(f"⚠️ DATA SAVED LOCALLY ONLY (GSheet Error)\n{id_name}")

     save_last_run(now)

     # FIXED: save counter after update
     data_num+=1
     if data_num>8:
      data_num=1
      day+=1

     save_counter(day,data_num)

     last_saved_time=now

    except Exception as e:
     send_alert(f"❌ ERROR: {e}")

  time.sleep(10)

if __name__=="__main__":
 threading.Thread(target=run_server,daemon=True).start()
 main()