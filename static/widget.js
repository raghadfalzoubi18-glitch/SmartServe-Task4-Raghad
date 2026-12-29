(() => {
  const base = new URL(document.currentScript.src).origin;
  const storageKey = 'smartserve-session:' + base;
  let session;
  try { session = localStorage.getItem(storageKey); } catch {}
  if (!session) {
    session = Array.from(crypto.getRandomValues(new Uint8Array(24)), b => b.toString(16).padStart(2,'0')).join('');
    try { localStorage.setItem(storageKey,session); } catch {}
  }
  const host=document.createElement('div'); document.body.append(host);
  const root=host.attachShadow({mode:'open'});
  root.innerHTML=`<style>
  *{box-sizing:border-box;font-family:Arial,sans-serif}button,input{font:inherit}
  #launch{position:fixed;bottom:22px;right:22px;background:#0e5681;color:white;border:0;border-radius:30px;padding:15px 20px;font-weight:bold;cursor:pointer;box-shadow:0 5px 25px #0e35544a;z-index:2147483000}
  #panel{position:fixed;bottom:85px;right:22px;max-width:calc(100vw - 30px);width:380px;height:min(590px,calc(100dvh - 115px));background:white;border:1px solid #dce3e8;border-radius:18px;box-shadow:0 16px 48px #19334d35;overflow:hidden;display:none;flex-direction:column;z-index:2147483000;color:#183348}
  #panel.open{display:flex}header{background:#123e61;color:white;padding:16px;display:flex;justify-content:space-between;align-items:center}header strong{display:block;font-size:18px}header span{font-size:12px;opacity:.9}#close{border:0;background:transparent;color:white;font-size:24px;cursor:pointer}#status{background:#eff6fa;padding:8px 12px;font-size:12px;text-align:center}#log{padding:15px;background:#f4f7f9;overflow:auto;flex:1;display:flex;flex-direction:column;gap:10px}
  .msg{padding:10px 13px;border-radius:12px;max-width:88%;white-space:pre-wrap;overflow-wrap:anywhere;font-size:14px;line-height:1.65;background:white;align-self:flex-start;color:#183348;border:1px solid #e6ebef}.user{background:#dcecf7;align-self:flex-end}.staff{border:1px solid #91c8a9}.source{font-size:11px;color:#38667a;margin-top:6px;white-space:normal}.staff-label{font-size:11px;color:#21864c;font-weight:bold}
  #quick{padding:8px;display:flex;gap:6px;flex-wrap:wrap;border-top:1px solid #e3e8ee}#quick button{background:white;border:1px solid #cbdce7;color:#164765;padding:6px 9px;border-radius:20px;font-size:12px;cursor:pointer}form{display:flex;gap:6px;padding:10px;border-top:1px solid #e3e8ee}input{flex:1;min-width:0;border:1px solid #cfdce4;border-radius:10px;padding:10px;color:#183348}form button{background:#0e5681;color:white;border:0;border-radius:10px;padding:10px 14px;cursor:pointer}#feedback{font-size:12px;color:#7b4a16;margin:0 12px;padding:3px}button:disabled{opacity:.6;cursor:wait}
  @media(max-width:420px){#panel{right:8px;bottom:78px;width:calc(100vw - 16px);max-width:none}#launch{right:10px;bottom:15px}}
  </style><button id="launch" aria-expanded="false">💬 تحدث معنا</button><section id="panel" dir="rtl" aria-label="SmartServe AI"><header><div><strong>SmartServe AI</strong><span>خدمة العملاء · Customer Support</span></div><button id="close" aria-label="إغلاق">×</button></header><div id="status">المساعد الذكي</div><div id="log" role="log"></div><div id="feedback" role="status"></div><div id="quick"></div><form><input dir="auto" maxlength="4000" aria-label="رسالة" placeholder="اكتب رسالتك / Message"><button type="submit">إرسال</button></form></section>`;
  const $=id=>root.getElementById(id), log=$('log'), status=$('status'), panel=$('panel'), input=root.querySelector('input'), btn=root.querySelector('form button');
  let busy=false, signature='', timer, currentStatus='bot';
  function draw(data) {
    const sig=JSON.stringify(data); if(sig===signature)return; signature=sig;
    log.replaceChildren();
    const rows=data.messages.length?data.messages:[{role:'assistant',content:'مرحباً بك! كيف يمكنني مساعدتك اليوم؟ / Hello! How can I help?',sources:[]}];
    for(const m of rows.filter(x=>x.role!=='tool')){
      const d=document.createElement('div');d.className='msg '+m.role;d.dir='auto';
      if(m.role==='staff'){const l=document.createElement('div');l.className='staff-label';l.textContent='فريق الدعم';d.append(l)}
      const t=document.createElement('div');t.textContent=m.content;d.append(t);
      for(const s of m.sources||[]){const b=document.createElement('div');b.className='source';b.textContent='المصدر: '+s.source+' · '+s.section;d.append(b)}
      log.append(d);
    }
    currentStatus=data.status; status.textContent={bot:'المساعد الذكي · AI Agent',waiting_human:'بانتظار موظف الدعم',human:'تتحدث الآن مع فريق الدعم',closed:'محادثة مغلقة'}[data.status]||'المساعد الذكي';
    log.scrollTop=log.scrollHeight;
  }
  async function refresh(){const r=await fetch(base+'/api/session/'+session);if(!r.ok)throw Error();draw(await r.json())}
  async function send(text){
    if(busy||!text.trim())return;busy=true;btn.disabled=true;input.value='';$('feedback').textContent=currentStatus==='bot'?'المساعد يكتب الآن… / Typing…':'جاري الإرسال… / Sending…';
    try{
      const r=await fetch(base+'/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({conversation_id:session,channel:'web',text})});
      const d=await r.json();await refresh();
      $('feedback').textContent=r.status===429?d.reply:!r.ok?'تعذر الإرسال. حاول مجدداً.':'';
      if(d.confirmation_required) addQuick(true); else addQuick(false);
    }catch{$('feedback').textContent='تعذر الاتصال. حاول مرة أخرى.'}
    finally{busy=false;btn.disabled=false;input.focus()}
  }
  function addQuick(confirm){$('quick').replaceChildren();const labels=confirm?['تأكيد','إلغاء التأكيد']:['الخدمات','الأسعار','حجز موعد','التحدث مع موظف'];for(const t of labels){const b=document.createElement('button');b.textContent=t;b.onclick=()=>send(t);$('quick').append(b)}}
  addQuick(false);
  function toggle(open){panel.classList.toggle('open',open);$('launch').setAttribute('aria-expanded',open);clearInterval(timer);if(open){refresh().catch(()=>{$('feedback').textContent='تعذر الاتصال بالخدمة.'});timer=setInterval(()=>{if(!busy)refresh().catch(()=>{})},2000);input.focus()}}
  $('launch').onclick=()=>toggle(!panel.classList.contains('open'));$('close').onclick=()=>toggle(false);
  root.querySelector('form').onsubmit=e=>{e.preventDefault();send(input.value)};
})();
