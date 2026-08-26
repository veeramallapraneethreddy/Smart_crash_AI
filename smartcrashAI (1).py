import pandas as pd
import smbus2
import serial
import time
import RPi.GPIO as GPIO
from sklearn.tree import DecisionTreeClassifier
from RPLCD.i2c import CharLCD

############################
# LCD SETUP
############################

lcd = CharLCD('PCF8574',0x27)

############################
# GPIO SETUP
############################

BUTTON = 17
BUZZER = 18

GPIO.setmode(GPIO.BCM)

GPIO.setup(BUTTON,GPIO.IN,pull_up_down=GPIO.PUD_UP)
GPIO.setup(BUZZER,GPIO.OUT)

############################
# TRAIN ML MODEL
############################

data = pd.read_csv("SmartCrashAI.csv")

# Use the column names from your dataset
X = data[['Acc_X','Acc_Y','Acc_Z']]
y = data['Severity']

model = DecisionTreeClassifier()
model.fit(X,y)

print("ML Model Ready")

############################
# MPU6050 SETUP
############################

bus = smbus2.SMBus(1)

Device_Address = 0x68
PWR_MGMT_1 = 0x6B
ACCEL_XOUT_H = 0x3B

bus.write_byte_data(Device_Address,PWR_MGMT_1,0)

def read_raw_data(addr):

    high = bus.read_byte_data(Device_Address,addr)
    low = bus.read_byte_data(Device_Address,addr+1)

    value = ((high<<8)|low)

    if value > 32768:
        value = value - 65536

    return value

############################
# GPS MODULE
############################

gps = serial.Serial("/dev/serial0",9600,timeout=1)

def get_location():

    while True:

        line = gps.readline().decode(errors='ignore')

        if "$GPGGA" in line:
            return line

############################
# GSM MODULE
############################

gsm = serial.Serial("/dev/serial0",9600,timeout=1)

def send_sms(number,message):

    gsm.write(b'AT+CMGF=1\r')
    time.sleep(1)

    cmd = 'AT+CMGS="' + number + '"\r'
    gsm.write(cmd.encode())

    time.sleep(1)

    gsm.write(message.encode())
    gsm.write(bytes([26]))

    print("SMS sent to",number)

############################
# CONTACT NUMBERS
############################

emergency_contact = "+911234567890"

hospital_numbers = [
"+911111111111",
"+912222222222"
]

############################
# CANCEL TIMER
############################

def cancel_timer():

    lcd.clear()
    lcd.write_string("Accident!")
    lcd.cursor_pos=(1,0)
    lcd.write_string("Cancel in 10s")

    for i in range(10):

        GPIO.output(BUZZER,True)

        if GPIO.input(BUTTON)==0:

            GPIO.output(BUZZER,False)

            lcd.clear()
            lcd.write_string("Alert Cancelled")

            print("Cancelled")

            time.sleep(2)

            return True

        time.sleep(1)

    GPIO.output(BUZZER,False)

    return False

############################
# MAIN LOOP
############################

while True:

    acc_x = read_raw_data(ACCEL_XOUT_H)
    acc_y = read_raw_data(ACCEL_XOUT_H+2)
    acc_z = read_raw_data(ACCEL_XOUT_H+4)

    ax = acc_x/16384.0
    ay = acc_y/16384.0
    az = acc_z/16384.0

    sample = pd.DataFrame([[ax,ay,az]], columns=['ax','ay','az'])
    prediction = model.predict(sample)

    if prediction[0] == 0:

        lcd.clear()
        lcd.write_string("Normal Movement")

    elif prediction[0] == 1:

        lcd.clear()
        lcd.write_string("Minor Accident")

    elif prediction[0] == 2:

        lcd.clear()
        lcd.write_string("Major Accident")

        cancelled = cancel_timer()

        if cancelled:
            continue

        location = get_location()

        message = "Major Accident!\nLocation:\n"+location

        for number in hospital_numbers:
            send_sms(number,message)

    elif prediction[0] == 3:

        lcd.clear()
        lcd.write_string("Severe Accident")

        cancelled = cancel_timer()

        if cancelled:
            continue

        location = get_location()

        message = "Severe Accident!\nLocation:\n"+location

        send_sms(emergency_contact,message)

    time.sleep(1)