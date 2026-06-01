from flask import Flask, render_template, request, jsonify
import serial
import threading
import smtplib
from email.mime.text import MIMEText
from datetime import datetime, timedelta

app = Flask(__name__)

date_sistem = {
    "temperatura": "--",
    "stare_led": "OFF",
    "inundatii_detectate": 0,
    "istoric_mesaje": {},
    "istoric_inundatii": {}
}

EMAIL_SENDER = "adresa_ta@gmail.com"
EMAIL_PASSWORD = "abcdefghijklmnop"
EMAIL_RECEIVER = "adresa_destinatar@yahoo.com"

try:
    ser = serial.Serial('COM7', 9600, timeout=1)
except Exception:
    ser = None


def trimite_email_alerta():
    try:
        msg = MIMEText("Sistemul a detectat o inundație la locație! Te rugăm să verifici.")
        msg['Subject'] = 'ALERTA INUNDATIE - Proiect Sincretic'
        msg['From'] = EMAIL_SENDER
        msg['To'] = EMAIL_RECEIVER

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, [EMAIL_RECEIVER], msg.as_string())
        server.quit()
    except Exception:
        pass


def citeste_serial():
    global date_sistem
    current_arduino_uptime = 0

    while True:
        try:
            if ser and ser.in_waiting > 0:
                linie = ser.readline().decode('utf-8', errors='ignore').strip()

                if linie.startswith("DATA:TEMP:"):
                    date_sistem["temperatura"] = linie.split(":")[2]

                elif linie == "ALERT:INUNDATIE":
                    date_sistem["inundatii_detectate"] += 1
                    trimite_email_alerta()

                elif linie.startswith("STATUS:LED_"):
                    date_sistem["stare_led"] = linie.split("_")[1]

                elif linie.startswith("SYNC_UPTIME:"):
                    current_arduino_uptime = int(linie.split(":")[1])

                elif linie.startswith("SYNC_MSG:"):
                    parti = linie.split(":", 2)
                    if len(parti) == 3:
                        mesaj_text = parti[2].strip()
                        if mesaj_text:
                            date_sistem["istoric_mesaje"][parti[1]] = mesaj_text

                elif linie.startswith("SYNC_FLOOD:"):
                    parti = linie.split(":")
                    if len(parti) == 3 and current_arduino_uptime > 0:
                        event_ms = int(parti[2])
                        secunde_trecute = (current_arduino_uptime - event_ms) / 1000.0

                        # VERIFICARE PENTRU A PREVENI DATELE DIN VIITOR
                        if secunde_trecute >= 0:
                            ora_reala = datetime.now() - timedelta(seconds=secunde_trecute)
                            date_sistem["istoric_inundatii"][parti[1]] = ora_reala.strftime("%d/%m/%Y %H:%M:%S")
                        else:
                            date_sistem["istoric_inundatii"][
                                parti[1]] = f"Înainte de repornire (Timp MCU: {event_ms // 1000}s)"
        except Exception:
            pass


if ser:
    thread = threading.Thread(target=citeste_serial, daemon=True)
    thread.start()


@app.route('/')
def index():
    return render_template('index.html', date=date_sistem)


@app.route('/status_component')
def status_component():
    return render_template('tabel_status.html', date=date_sistem)


@app.route('/logs_component')
def logs_component():
    return render_template('tabel_logs.html', date=date_sistem)


@app.route('/api/led', methods=['POST'])
def control_led():
    actiune = request.form.get('actiune')
    if ser:
        if actiune == 'ON':
            ser.write(b'A\n')
        elif actiune == 'OFF':
            ser.write(b'S\n')
    return jsonify({"status": "success", "actiune": actiune})


@app.route('/api/mesaj', methods=['POST'])
def trimite_mesaj():
    text_mesaj = request.form.get('mesaj')
    if ser and text_mesaj:
        comanda = f"MSG:{text_mesaj}\n"
        ser.write(comanda.encode('utf-8'))
    return jsonify({"status": "success", "mesaj_trimis": text_mesaj})


@app.route('/api/sync', methods=['POST'])
def sync_data():
    if ser:
        ser.write(b'SYNC\n')
    return jsonify({"status": "success"})


@app.route('/api/delete_flood/<id>', methods=['POST'])
def delete_flood(id):
    if ser:
        comanda = f"DEL:{id}\n"
        ser.write(comanda.encode('utf-8'))
        if id in date_sistem["istoric_inundatii"]:
            del date_sistem["istoric_inundatii"][id]
    return jsonify({"status": "success"})


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False, port=5000)