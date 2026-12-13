"""Modern conversion intents around the existing validated converter."""
import json,time,uuid,threading
from pathlib import Path
from local_edit_queue import LocalEditQueue
from platform_compat import modern_preference_file
import localized_widgets as ctk
from localization import RawText

class ConversionQueue(LocalEditQueue):
    def add(self,args):
        if len(self.pending())>=64:raise ValueError('native_queue_limit_64')
        source=Path(args[0]);row=dict(id=uuid.uuid4().hex,state='queued',args=args,sha256=self.digest(source),updated=time.time())
        with self.lock:self.save(row)
        return row['id']
    def _run_locked(self,jid,worker,progress):
        row=json.loads((self.root/(jid+'.json')).read_text(encoding='utf-8'))
        if row['state']=='completed':raise ValueError('queue_job_completed')
        try:
            if self.digest(row['args'][0])!=row['sha256']:raise ValueError('queue_source_changed')
            row.update(state='running',updated=time.time());self.save(row)
            result=worker(*row['args'])
            row.update(state='completed' if result and result.get('path') else (result or {}).get('state','failed'),updated=time.time())
            self.save(row);return result
        except Exception:
            row.update(state='failed',updated=time.time());self.save(row);raise

def install(app):
    queue=app.conversion_queue=ConversionQueue(modern_preference_file('conversion-queue.json').parent/'conversion-queue')
    original=app.donustur_worker
    def work(*args,jid=None):
        try:
            if len(args)>1 and args[1] not in ('Video Dönüştür','Ses Dönüştür','Videoyu Sese Dönüştür','Görsel Formatı Değiştir'):return original(*args)
            jid=jid or queue.add(args)
            return queue.run(jid,original,None)
        except Exception as exc:
            app.after(0,lambda text=str(exc):app.lbl_c_durum.configure(text=RawText(text)))
            app.after(0,lambda:app.btn_donustur_baslat.configure(state='normal'))
    app.donustur_worker=work
    def recover():
        if app.btn_donustur_baslat.cget('state')=='disabled':return
        window=ctk.CTkToplevel(app);window.title('Dönüşüm kuyruğunu kurtar');window.geometry('540x340')
        body=ctk.CTkScrollableFrame(window);body.pack(fill='both',expand=True)
        ctk.CTkLabel(body,text='Kaynak hash doğrulaması sonrası yeniden başlatılır.',wraplength=470).pack(pady=8)
        def resume(jid):
            if app.btn_donustur_baslat.cget('state')=='disabled':return
            app._convert_cancel_event.clear();app.btn_donustur_baslat.configure(state='disabled');app.btn_donustur_iptal.configure(state='normal');window.destroy()
            threading.Thread(target=lambda:work(jid=jid),daemon=True).start()
        rows=queue.pending()
        if not rows:ctk.CTkLabel(body,text='Bekleyen dönüşüm yok.').pack()
        for row in rows:ctk.CTkButton(body,text=RawText(f"{Path(row['args'][0]).name} · {row['state']}"),command=lambda j=row['id']:resume(j)).pack(fill='x',pady=4)
    app.recover_conversion_queue=recover
    ctk.CTkButton(app.panel_convert,text='Bekleyen dönüşümleri kurtar',command=recover).pack(before=app.btn_donustur_baslat,fill='x',padx=20,pady=8)
