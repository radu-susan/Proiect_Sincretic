from flask import Flask, render_template, request, jsonify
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
comenzi_in_asteptare = []

EMAIL_SENDER = "adresa_ta@gmail.com"
EMAIL_PASSWORD = "abcdefghijklmnop"
EMAIL_RECEIVER = "adresa_destinatar@yahoo.com"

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


@app.route('/')
def index(): return render_template('index.html', date=date_sistem)

@app.route('/status_component')
def status_component(): return render_template('tabel_status.html', date=date_sistem)

@app.route('/logs_component')
def logs_component(): return render_template('tabel_logs.html', date=date_sistem)


@app.route('/api/led', methods=['POST'])
def control_led():
    actiune = request.form.get('actiune')
    if actiune == 'ON': comenzi_in_asteptare.append('A\n')
    elif actiune == 'OFF': comenzi_in_asteptare.append('S\n')
    return jsonify({"status": "success"})

@app.route('/api/mesaj', methods=['POST'])
def trimite_mesaj():
    text = request.form.get('mesaj')
    if text: comenzi_in_asteptare.append(f"MSG:{text}\n")
    return jsonify({"status": "success"})

@app.route('/api/sync', methods=['POST'])
def sync_data():
    comenzi_in_asteptare.append('SYNC\n')
    return jsonify({"status": "success"})

@app.route('/api/delete_flood/<id>', methods=['POST'])
def delete_flood(id):
    comenzi_in_asteptare.append(f"DEL:{id}\n")
    if id in date_sistem["istoric_inundatii"]:
        del date_sistem["istoric_inundatii"][id]
    return jsonify({"status": "success"})


@app.route('/api/bridge/comenzi', methods=['GET'])
def get_comenzi():
    comenzi = list(comenzi_in_asteptare)
    comenzi_in_asteptare.clear() # Golim coada după ce a fost citită
    return jsonify({"comenzi": comenzi})

@app.route('/api/bridge/update', methods=['POST'])
def update_data():
    global date_sistem
    date_primite = request.json
    if not date_primite: return jsonify({"error": "No data"}), 400

    linie = date_primite.get('linie_seriala', '')
    uptime = date_primite.get('uptime', 0)

    if linie.startswith("DATA:TEMP:"):
        date_sistem["temperatura"] = linie.split(":")[2]
    elif linie == "ALERT:INUNDATIE":
        date_sistem["inundatii_detectate"] += 1
        trimite_email_alerta()
    elif linie.startswith("STATUS:LED_"):
        date_sistem["stare_led"] = linie.split("_")[1]
    elif linie.startswith("SYNC_MSG:"):
        parti = linie.split(":", 2)
        if len(parti) == 3 and parti[2].strip():
            date_sistem["istoric_mesaje"][parti[1]] = parti[2].strip()
    elif linie.startswith("SYNC_FLOOD:"):
        parti = linie.split(":")
        if len(parti) == 3 and uptime > 0:
            event_ms = int(parti[2])
            sec = (uptime - event_ms) / 1000.0
            if sec >= 0:
                ora = datetime.now() - timedelta(seconds=sec)
                date_sistem["istoric_inundatii"][parti[1]] = ora.strftime("%d/%m/%Y %H:%M:%S")
            else:
                date_sistem["istoric_inundatii"][parti[1]] = f"Înainte de repornire"

    return jsonify({"status": "ok"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)