"""Build a portable, synthetic HTML demo from the shipped UI. No external runtime assets."""
import base64
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from abrin_panel.config import Settings
from abrin_panel.pbx import DemoPBX

static=ROOT/"abrin_panel/static"
html=(static/"index.html").read_text()
css=(static/"app.css").read_text()
javascript=(static/"app.js").read_text()
font="data:font/woff2;base64,"+base64.b64encode((static/"fonts/Vazirmatn-Regular.woff2").read_bytes()).decode()
logo="data:image/svg+xml;base64,"+base64.b64encode((static/"abrin-logo.svg").read_bytes()).decode()
css=css.replace("/static/fonts/Vazirmatn-Regular.woff2",font)
html=html.replace('/static/abrin-logo.svg',logo)
html=html.replace('<link rel="stylesheet" href="/static/app.css">','<style>'+css+'</style>')
html=html.replace('<script defer src="/static/app.js"></script>','')
sample=DemoPBX(Settings()).snapshot()
sample['updated_at']='2026-12-23T12:00:00+00:00'
snapshot=json.dumps(sample,ensure_ascii=False).replace('<','\\u003c')
shim=r"""
// Portable preview: only synthetic data. All fetch calls stay in this document.
(()=>{
  const sample=__SNAPSHOT__;
  let signedIn=false;
  const actor={id:0,username:'demo-viewer',role:'viewer',extension:'',csrf:'offline-preview-only'};
  window.fetch=async (input,options={})=>{
    const path=String(input);
    let data={},status=200;
    if(path==='/api/public')data={demo:true,brand:'ABRIN',version:'0.1.0rc1',authenticated:signedIn};
    else if(path==='/api/demo'){signedIn=true;data=actor;}
    else if(path==='/api/me'){data=signedIn?actor:{detail:'authentication_required'};status=signedIn?200:401;}
    else if(path==='/api/logout'){signedIn=false;data={ok:true};}
    else if(path==='/api/snapshot'&&signedIn){
      data=JSON.parse(JSON.stringify(sample));
      data.updated_at=new Date().toISOString();
      data.calls.forEach(c=>c.can_control=false);
    }else{data={detail:'demo_read_only'};status=403;}
    return new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
  };
})();
""".replace('__SNAPSHOT__',snapshot)
html=html.replace('</body>','<script>'+shim+'\n'+javascript.replace('</script','<\\/script')+'</script></body>')
html=html.replace('ابرین | پنل اپراتور','ابرین | پیش‌نمایش آفلاین پنل اپراتور')
html=html.replace('نسخهٔ نمایشی · اطلاعات ساختگی است و هیچ تماس واقعی برقرار نمی‌شود.','پیش‌نمایش آفلاین · داده‌ها ساختگی‌اند و این فایل به مرکز تلفن متصل نمی‌شود.')
output=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'demo/index.html'
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text('\n'.join(line.rstrip() for line in html.splitlines())+'\n',encoding='utf-8')
print(output)
