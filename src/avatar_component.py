"""
avatar_component.py — free "Friendly Advisor" avatar (no GPU, no API key).
A polished illustrated advisor (shirt + tie, warm face) that blinks and moves
its mouth while speaking the coach's message via the browser Web Speech API.
Language depends on device voices; on Google Cloud use Cloud Text-to-Speech
for guaranteed Hindi/Telugu/Tamil.
"""
from __future__ import annotations
import json


def avatar_html(text: str, lang: str = "en-IN", height: int = 200) -> str:
    safe = json.dumps(text)
    return f"""
<div style="font-family:system-ui;background:#16273a;border-radius:14px;padding:12px;
            display:flex;align-items:center;gap:14px;">
  <svg id="face" width="92" height="104" viewBox="0 0 120 140" style="flex-shrink:0;">
    <rect x="16" y="98" width="88" height="44" rx="20" fill="#1f6feb"/>
    <rect x="50" y="92" width="20" height="18" fill="#f2c9a0"/>
    <path d="M48 96 L60 118 L72 96 Z" fill="#ffffff"/>
    <path d="M56 100 L60 118 L64 100 Z" fill="#d0433b"/>
    <circle cx="60" cy="58" r="34" fill="#f2c9a0"/>
    <path d="M26 50 Q60 10 94 50 L94 38 Q60 16 26 38 Z" fill="#2b2018"/>
    <ellipse id="eyeL" cx="48" cy="58" rx="4" ry="5" fill="#241a12"/>
    <ellipse id="eyeR" cx="72" cy="58" rx="4" ry="5" fill="#241a12"/>
    <path d="M41 50 Q48 46 55 50" stroke="#2b2018" stroke-width="2" fill="none"/>
    <path d="M65 50 Q72 46 79 50" stroke="#2b2018" stroke-width="2" fill="none"/>
    <ellipse id="mouth" cx="60" cy="76" rx="9" ry="3" fill="#8a4a3a"/>
    <circle cx="42" cy="70" r="4.5" fill="#f0a0a0" opacity="0.45"/>
    <circle cx="78" cy="70" r="4.5" fill="#f0a0a0" opacity="0.45"/>
  </svg>
  <div style="flex:1;">
    <div style="font-size:12px;color:#8b949e;margin-bottom:6px;">Your coach can read this aloud:</div>
    <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
      <select id="voiceLang" style="background:#0d1117;color:#c9d1d9;border:1px solid #30363d;
              border-radius:8px;padding:6px 8px;font-size:13px;">
        <option value="en-IN">English</option><option value="hi-IN">Hindi</option>
        <option value="te-IN">Telugu</option><option value="ta-IN">Tamil</option>
        <option value="kn-IN">Kannada</option>
      </select>
      <button id="speakBtn" style="background:#1f6feb;color:#fff;border:none;border-radius:8px;
              padding:7px 16px;font-size:13px;cursor:pointer;">&#9654; Listen</button>
      <button id="stopBtn" style="background:#30363d;color:#fff;border:none;border-radius:8px;
              padding:7px 11px;font-size:13px;cursor:pointer;">&#9632;</button>
    </div>
    <div id="warn" style="font-size:11px;color:#8b949e;margin-top:6px;"></div>
  </div>
</div>
<script>
(function(){{
  const text={safe};
  const mouth=document.getElementById('mouth');
  const eyeL=document.getElementById('eyeL'), eyeR=document.getElementById('eyeR');
  let talk=null;
  function startTalk(){{ let o=true; talk=setInterval(()=>{{ mouth.setAttribute('ry',o?'8':'3'); o=!o; }},130); }}
  function stopTalk(){{ clearInterval(talk); mouth.setAttribute('ry','3'); }}
  setInterval(()=>{{ eyeL.setAttribute('ry','0.6'); eyeR.setAttribute('ry','0.6');
    setTimeout(()=>{{ eyeL.setAttribute('ry','5'); eyeR.setAttribute('ry','5'); }},140); }},3200);
  function pick(l){{ const vs=window.speechSynthesis.getVoices();
    return vs.find(v=>v.lang===l)||vs.find(v=>v.lang&&v.lang.startsWith(l.split('-')[0]))||null; }}
  document.getElementById('speakBtn').onclick=function(){{
    window.speechSynthesis.cancel();
    const u=new SpeechSynthesisUtterance(text);
    const l=document.getElementById('voiceLang').value; u.lang=l;
    const v=pick(l);
    if(v){{ u.voice=v; document.getElementById('warn').textContent=''; }}
    else {{ document.getElementById('warn').textContent="(This language's voice isn't on this device — English will play. Cloud TTS fixes this.)"; }}
    u.rate=0.98; u.onstart=startTalk; u.onend=stopTalk; u.onerror=stopTalk;
    window.speechSynthesis.speak(u);
  }};
  document.getElementById('stopBtn').onclick=function(){{ window.speechSynthesis.cancel(); stopTalk(); }};
  window.speechSynthesis.onvoiceschanged=function(){{}};
}})();
</script>
"""
