#include <WiFi.h>
#include <HTTPClient.h>
#include "DHT.h"

#define DHTPIN 4
#define DHTTYPE DHT22
#define MQ135PIN 34

DHT dht(DHTPIN,DHTTYPE);

const char* ssid="Borshon";
const char* password="Adnan123";
String server="http://192.168.0.102:5000/data";

void setup(){
Serial.begin(115200);
dht.begin();
Serial.println("System Started. Sensors are warming up...");
}

void loop(){
// 1. Turn Wi-Fi ON and connect
Serial.println("Connecting to WiFi...");
WiFi.begin(ssid,password);

int attempts=0;
while(WiFi.status()!=WL_CONNECTED && attempts<20){
delay(500);
Serial.print(".");
attempts++;
}

// 2. If connected, read sensors and send data
if(WiFi.status()==WL_CONNECTED){
Serial.println("\nWiFi Connected. Reading sensors...");

float h=dht.readHumidity();
float t=dht.readTemperature();
int raw=analogRead(MQ135PIN);
float mq=(raw/4095.0)*3.3*2.0;

if(!isnan(h)&&!isnan(t)){
HTTPClient http;
http.begin(server);
http.addHeader("Content-Type","application/x-www-form-urlencoded");
String data="temp="+String(t)+"&hum="+String(h)+"&mq="+String(mq);
int code=http.POST(data);
Serial.print("Server Response Code: ");
Serial.println(code);
http.end();
}else{
Serial.println("Sensor read error!");
}
}else{
Serial.println("\nWiFi connection failed this round.");
}

// 3. Turn Wi-Fi OFF completely to save network power
Serial.println("Disconnecting WiFi to save power...");
WiFi.disconnect(true);
WiFi.mode(WIFI_OFF);

// 4. Wait for 30 minutes (30 mins * 60 secs * 1000 millis)
Serial.println("Waiting 30 minutes until next reading...");
delay(1800000);
}