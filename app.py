
from flask import Flask, request, jsonify, render_template_string
import math

app = Flask(__name__)

PAGE = r"""
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TRADING GPT V3</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#05070c;color:#eee;font-family:Arial,sans-serif}
header{text-align:center;padding:24px 10px;color:#fff}
header h1{letter-spacing:2px;color:#dce5ff}
header p{color:#8894a9}
main{max-width:700px;margin:auto;padding:15px}
.panel{background:#111722;border:1px solid #283247;border-radius:18px;padding:20px;margin-bottom:18px}
.cube{height:180px;width:180px;margin:20px auto;display:grid;place-items:center;border:2px solid #7486b8;border-radius:25px;background:linear-gradient(140deg,#253452,#111522);box-shadow:0 0 35px #34466b55;transform:rotate(-3deg)}
#signal{font-size:30px;font-weight:bold;transform:rotate(3deg)}
button{width:100%;padding:17px;border:0;border-radius:12px;background:#dce5ff;color:#101522;font-size:18px;font-weight:bold}
button:disabled{opacity:.5}
textarea{width:100%;height:190px;background:#080c13;color:#b9e5ff;border:1px solid #303d54;border-radius:12px;padding:12px;direction:ltr}
select,input{width:100%;padding:12px;background:#080c13;color:white;border:1px solid #303d54;border-radius:10px;margin:8px 0}
.small{font-size:13px;color:#8e9bb1;line-height:1.7}
#reason{color:#b7c6e8;line-height:1.7}
</style>
</head>
<body>
<header>
<h1>TRADING GPT V3</h1>
<p>Real Candle Analysis • MACD • RSI • ADX</p>
</header>
<main>
<div class="panel">
<div class="cube"><div id="signal">READY</div></div>
<div id="reason" style="text-align:center">أرسل بيانات الشموع الحقيقية لبدء التحليل</div>
<br>
<label>زوج التداول</label>
<input id="pair" value="EUR/USD OTC">
<label>مدة الصفقة</label>
<select id="duration">
<option>1 دقيقة</option>
<option>5 ثوانٍ</option>
<option>15 ثانية</option>
<option>30 ثانية</option>
<option>3 دقائق</option>
<option>5 دقائق</option>
</select>
</div>
<div class="panel">
<h3>بيانات الشموع OHLC</h3>
<p class="small">ضع هنا بيانات 50 شمعة أو أكثر بصيغة JSON. كل شمعة تحتوي open وhigh وlow وclose. لا تستخدم بيانات تجريبية لصفقات حقيقية.</p>
<textarea id="candles" placeholder='[{"open":1.1,"high":1.12,"low":1.09,"close":1.11}, ...]'></textarea>
<br><br>
<button id="btn" onclick="analyze()">تحليل السوق الآن</button>
<p class="small" id="status"></p>
</div>
<div class="panel">
<h3>المؤشرات المستخدمة</h3>
<p>MACD 12 / 26 / 9</p>
<p>RSI 14</p>
<p>ADX 14</p>
<p class="small">نسبة الثقة هي درجة توافق المؤشرات وليست احتمالًا مضمونًا للربح.</p>
</div>
</main>
<script>
async function analyze(){
 const btn=document.getElementById('btn');
 const status=document.getElementById('status');
 btn.disabled=true;
 status.textContent='جارٍ تحليل الشموع والمؤشرات...';
 document.getElementById('signal').textContent='...';
 try{
  const candles=JSON.parse(document.getElementById('candles').value);
  const r=await fetch('/api/signal',{
   method:'POST',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({pair:document.getElementById('pair').value,
    duration:document.getElementById('duration').value,candles:candles})
  });
  const data=await r.json();
  if(!r.ok) throw new Error(data.error||'Analysis error');
  document.getElementById('signal').textContent=data.signal;
  document.getElementById('reason').textContent=data.reason;
  status.textContent='RSI: '+data.rsi+' | ADX: '+data.adx+
   ' | MACD: '+data.macd+' | توافق المؤشرات: '+data.confidence+'%';
 }catch(e){
  document.getElementById('signal').textContent='ERROR';
  status.textContent=e.message;
 }finally{btn.disabled=false}
}
</script>
</body>
</html>
"""

def ema(values, period):
    result = [None] * len(values)
    if len(values) < period:
        return result
    start = sum(values[:period]) / period
    result[period - 1] = start
    alpha = 2 / (period + 1)
    prev = start
    for i in range(period, len(values)):
        prev = values[i] * alpha + prev * (1 - alpha)
        result[i] = prev
    return result

def rsi(values, period=14):
    if len(values) <= period:
        return None
    gains, losses = [], []
    for i in range(1, len(values)):
        diff = values[i] - values[i - 1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    return 100 - (100 / (1 + avg_gain / avg_loss))

def adx(candles, period=14):
    if len(candles) < period * 2 + 1:
        return None, None, None

    tr, plus_dm, minus_dm = [], [], []
    for i in range(1, len(candles)):
        c, p = candles[i], candles[i - 1]
        up = c["high"] - p["high"]
        down = p["low"] - c["low"]
        tr.append(max(c["high"] - c["low"],
                     abs(c["high"] - p["close"]),
                     abs(c["low"] - p["close"])))
        plus_dm.append(up if up > down and up > 0 else 0)
        minus_dm.append(down if down > up and down > 0 else 0)

    atr = sum(tr[:period])
    plus = sum(plus_dm[:period])
    minus = sum(minus_dm[:period])
    dx_values = []

    for i in range(period, len(tr)):
        atr = atr - atr / period + tr[i]
        plus = plus - plus / period + plus_dm[i]
        minus = minus - minus / period + minus_dm[i]

        pdi = 100 * plus / atr if atr else 0
        mdi = 100 * minus / atr if atr else 0
        dx = 100 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi else 0
        dx_values.append(dx)

    if len(dx_values) < period:
        return None, None, None

    current_adx = sum(dx_values[:period]) / period
    for value in dx_values[period:]:
        current_adx = (current_adx * (period - 1) + value) / period

    return current_adx, pdi, mdi

def analyze_candles(candles):
    if len(candles) < 40:
        raise ValueError("نحتاج 40 شمعة على الأقل لتحليل المؤشرات")

    for c in candles:
        for k in ("open", "high", "low", "close"):
            c[k] = float(c[k])
        if c["high"] < c["low"]:
            raise ValueError("بيانات الشمعة غير صحيحة")

    closes = [c["close"] for c in candles]
    fast = ema(closes, 12)
    slow = ema(closes, 26)

    macd_line = [
        fast[i] - slow[i] if fast[i] is not None and slow[i] is not None else None
        for i in range(len(closes))
    ]
    valid_macd = [x for x in macd_line if x is not None]
    signal_line = ema(valid_macd, 9)

    current_macd = valid_macd[-1]
    current_signal = signal_line[-1]
    previous_macd = valid_macd[-2]
    previous_signal = signal_line[-2]

    current_rsi = rsi(closes, 14)
    current_adx, pdi, mdi = adx(candles, 14)

    if current_rsi is None or current_adx is None:
        raise ValueError("بيانات غير كافية")

    score = 0
    reasons = []

    if current_macd > current_signal:
        score += 1
        reasons.append("MACD إيجابي")
    else:
        score -= 1
        reasons.append("MACD سلبي")

    if current_macd > previous_macd:
        score += 1
        reasons.append("زخم MACD صاعد")
    elif current_macd < previous_macd:
        score -= 1
        reasons.append("زخم MACD هابط")

    if current_rsi > 50 and current_rsi < 70:
        score += 1
        reasons.append("RSI يدعم الصعود")
    elif current_rsi < 50 and current_rsi > 30:
        score -= 1
        reasons.append("RSI يدعم الهبوط")

    if pdi > mdi:
        score += 1
        reasons.append("+DI أعلى")
    elif mdi > pdi:
        score -= 1
        reasons.append("-DI أعلى")

    if current_adx < 18 or current_rsi >= 70 or current_rsi <= 30:
        signal = "انتظار"
    elif score >= 3 and current_adx >= 18:
        signal = "صعود"
    elif score <= -3 and current_adx >= 18:
        signal = "هبوط"
    else:
        signal = "انتظار"

    confidence = min(90, 50 + abs(score) * 8)
    if signal == "انتظار":
        confidence = 50

    return {
        "signal": signal,
        "confidence": confidence,
        "rsi": round(current_rsi, 2),
        "adx": round(current_adx, 2),
        "macd": "صاعد" if current_macd > current_signal else "هابط",
        "reason": " | ".join(reasons)
    }

@app.route("/")
def home():
    return render_template_string(PAGE)

@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/signal", methods=["POST"])
def signal():
    try:
        data = request.get_json(force=True)
        candles = data.get("candles", [])
        result = analyze_candles(candles)
        result["pair"] = data.get("pair", "Unknown")
        result["duration"] = data.get("duration", "1 minute")
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 400

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
