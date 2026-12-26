from pathlib import Path
import argparse, html, json, re, shutil
from html.parser import HTMLParser
from collections import defaultdict
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

BASE = "https://abhary.github.io/aysa-legal-hub/"
LANG = {"fa":"فارسی","en":"English","ar":"العربية","zh":"中文","ru":"Русский","fr":"Français","de":"Deutsch","tr":"Türkçe","es":"Español","hi":"हिन्दी"}
NOTICE = {"fa":"اطلاعات عمومی است و جایگزین مشاوره حقوقی موردی نیست. قوانین جاری و صلاحیت قضایی را بررسی کنید.","en":"General information, not individual legal advice. Check the current law and applicable jurisdiction.","ar":"معلومات عامة وليست استشارة قانونية فردية. تحقق من القانون الساري والاختصاص القضائي.","zh":"本文为一般信息，不构成个别法律意见。请核实现行法律及适用司法管辖区。","ru":"Общая информация, не индивидуальная юридическая консультация. Проверьте действующее право и применимую юрисдикцию.","fr":"Informations générales, sans conseil juridique personnalisé. Vérifiez le droit en vigueur et la juridiction applicable.","de":"Allgemeine Informationen, keine individuelle Rechtsberatung. Prüfen Sie das geltende Recht und die zuständige Rechtsordnung.","tr":"Genel bilgilendirmedir, kişiye özel hukuki danışmanlık değildir. Yürürlükteki hukuku ve yetkili yargı alanını kontrol edin.","es":"Información general, no asesoramiento jurídico individual. Verifique la legislación vigente y la jurisdicción aplicable.","hi":"यह सामान्य जानकारी है, व्यक्तिगत कानूनी सलाह नहीं। वर्तमान कानून और लागू क्षेत्राधिकार की जाँच करें।"}
GROUP = {"corporate":"Company governance","contracts":"Contracts & commercial agreements","labor":"Employment","tax":"Tax & trade compliance","property":"Real estate & leases","ip":"Technology & intellectual property","disputes":"Dispute resolution"}
MAP = ["corporate","contracts","labor","tax","property","contracts","ip","disputes","ip","corporate","contracts","contracts","corporate","tax","contracts","disputes","labor","ip","property","ip","corporate","contracts","contracts","contracts","property"]
class Plain(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.paras=[]; self.cur=[]
    def handle_starttag(self,tag,attrs):
        if tag not in ("p","a","strong","em","br"): raise ValueError(f"Unexpected tag {tag}")
        if tag=="br": self.cur.append(" ")
    def handle_endtag(self,tag):
        if tag=="p":
            self.paras.append("".join(self.cur).strip()); self.cur=[]
    def handle_data(self,data): self.cur.append(data)
class SafeArticle(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out=[]; self.stack=[]; self.links=0
    def handle_starttag(self,tag,attrs):
        if tag=="p" and not attrs and not self.stack:
            self.out.append("<p>"); self.stack.append(tag)
        elif tag=="a" and self.stack==["p"] and attrs==[("href","https://aysagroup.ir/")]:
            self.out.append('<a href="https://aysagroup.ir/" rel="nofollow" title="Aysa Legal Group homepage">')
            self.stack.append(tag); self.links+=1
        else: raise ValueError("Unexpected article markup")
    def handle_endtag(self,tag):
        if not self.stack or self.stack.pop()!=tag: raise ValueError("Unbalanced markup")
        self.out.append("</"+tag+">")
    def handle_data(self,data):
        if not self.stack and data.strip(): raise ValueError("Text outside article paragraph")
        self.out.append(html.escape(data))
    def handle_startendtag(self,tag,attrs): raise ValueError("Unexpected article markup")
    def handle_comment(self,data): raise ValueError("Unexpected article comment")
    def render(self,source):
        self.feed(source); self.close()
        if self.stack or self.links!=3: raise ValueError("Three exact publisher links required")
        return "".join(self.out)

def esc(s): return html.escape(str(s),quote=True)
def load(path,preview):
    rows=[json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids=set(); titles=set(); approved=[]
    for r in rows:
        i=r["id"]; title=r["title"]; lang=r["lang"]
        if not re.fullmatch(r"aysa-clean-\d\d-[a-z]{2}",i) or i in ids or title in titles or lang not in LANG: raise ValueError("Invalid/duplicate metadata")
        ids.add(i); titles.add(title)
        if not preview:
            if r.get("editorial_status")!="APPROVED" or r.get("distribution")!="github-pages" or not r.get("reviewed_on") or not r.get("jurisdiction") or r.get("reviewed_by")!="publisher" or i=="aysa-clean-06-en": raise ValueError("Only publisher-approved, single-channel content may enter publication")
            for s in r.get("sources",[]):
                if urlparse(s).scheme!="https" or not urlparse(s).netloc: raise ValueError("Invalid source URL")
        p=Plain(); p.feed(r["content_html"]); r["paragraphs"]=p.paras
        if not p.paras or any(re.search(r"ChatGPT|Gemini|OpenAI",s,re.I) for s in [title,*p.paras]): raise ValueError("Invalid public content")
        n=int(i.split("-")[2]); r["group"]=MAP[n-1]
        approved.append(r)
    if not approved: raise ValueError("No reviewed articles available")
    return approved
CSS="""*{box-sizing:border-box}body{margin:0;font:16px/1.75 system-ui,sans-serif;background:#f4f6f7;color:#152a35}main{max-width:1020px;margin:auto;padding:28px 20px 60px}header{background:#123a49;color:white;padding:20px max(20px,calc((100vw - 980px)/2))}header a{color:white;text-decoration:none;font-weight:700}h1{font-size:clamp(1.7rem,4vw,2.7rem);line-height:1.2}p{max-width:74ch}a{color:#155a69}nav a{display:inline-block;margin:4px;padding:8px 13px;background:#e4edf0;border-radius:20px;text-decoration:none}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:13px}.card{background:white;border:1px solid #dfe5e7;padding:18px;border-radius:12px;box-shadow:0 2px 6px #152a3510}.card a{text-decoration:none;font-weight:650}.note{border-left:4px solid #b98421;padding:12px;background:#fff2d6}.badge{display:block;color:#56717a;font-size:.85rem}article{background:white;padding:clamp(16px,5vw,36px);border-radius:14px}footer{border-top:1px solid #d4dfdf;margin-top:35px;padding-top:16px;color:#49626b;font-size:.9rem}[dir=rtl]{text-align:right}"""
def main():
    a=argparse.ArgumentParser(); a.add_argument("--input",type=Path,required=True); a.add_argument("--out",type=Path,required=True); a.add_argument("--base",default=BASE); a.add_argument("--preview",action="store_true"); v=a.parse_args()
    base=v.base.rstrip("/")+"/"; rows=load(v.input,v.preview); out=v.out
    if out.exists(): raise ValueError("Use a new empty output directory")
    out.mkdir(parents=True)
    (out/"style.css").write_text(CSS,encoding="utf-8")
    pagepaths=[]
    def save(path,title,body,lang="en"):
        rel="../"*path.count("/"); direction="rtl" if lang in ("fa","ar") else "ltr"; robots='<meta name="robots" content="noindex,nofollow">' if v.preview else f'<link rel="canonical" href="{esc(base+path)}">'
        note='<p class="note">Private editorial preview · Not legal advice · Jurisdiction and legal claims require review before publication.</p>' if v.preview else f'<p class="note">{esc(NOTICE[lang])}</p>'
        target=out/path; target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(f'<!doctype html><html lang="{lang}" dir="{direction}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{robots}<title>{esc(title)} | Aysa Legal Hub</title><link rel="stylesheet" href="{rel}style.css"></head><body><header><a href="{rel}index.html">Aysa Legal Hub</a></header><main>{note}{body}<footer>Aysa Legal Group · Legal reading resources</footer></main></body></html>',encoding="utf-8")
        pagepaths.append(path)
    bylang=defaultdict(list); bytopic=defaultdict(list)
    for r in rows: bylang[r["lang"]].append(r); bytopic[r["group"]].append(r)
    def cards(items,rel):
        return '<div class="grid">'+''.join(f'<div class="card"><span class="badge">{esc(LANG[r["lang"]])} · {esc(GROUP[r["group"]])}</span><a href="{rel}articles/{esc(r["id"])}.html">{esc(r["title"])}</a></div>' for r in items)+'</div>'
    nav='<nav>'+''.join(f'<a href="languages/{k}.html">{esc(LANG[k])} ({len(items)})</a>' for k,items in bylang.items())+'</nav>'
    topics='<nav>'+''.join(f'<a href="topics/{k}.html">{esc(GROUP[k])}</a>' for k in bytopic)+'</nav>'
    brand='<p><a rel="nofollow" href="https://aysagroup.ir/">Aysa Legal Group</a></p>' if not v.preview else ''
    if not v.preview:
        fields = ["شناسه قرارداد و شماره تغییر", "تاریخ درخواست و نام درخواست‌کننده", "شماره بند و متن پیشین", "متن پیشنهادی و نسخه پیوست", "اثر بر مبلغ، واحد پول و پرداخت", "اثر بر تحویل و وابستگی‌ها", "وضعیت، مسئول پیگیری و موعد بازبینی", "مرجع تصمیم، تاریخ اجرا و نشانی سند نهایی"]
        form = ''.join(f'<label>{label}<textarea rows="2" autocomplete="off"></textarea></label>' for label in fields)
        save("tools/amendments.html", "دفتر ثبت تغییرات قرارداد", '''<article>
<style>textarea[hidden]{display:none}textarea{display:block;width:100%;box-sizing:border-box;font:inherit;border:1px solid #8798a0;border-radius:6px;margin:.3rem 0 1rem;padding:.4rem}label{display:block;break-inside:avoid}button{padding:.6rem 1rem;font:inherit;cursor:pointer} @media print{header,button,details,footer,.hint{display:none}main,article{margin:0;padding:0}textarea{height:auto;overflow:visible}body{font-size:11pt;color:black}label{margin-bottom:10pt}pre{white-space:pre-wrap;overflow-wrap:anywhere;min-height:2em;border-bottom:1px solid #888;font:inherit;margin:0}}</style>
<h1>دفتر ثبت تغییرات قرارداد</h1>
<p>برای هر تغییر یک برگه بسازید. پیشنهاد را با تصمیم نهایی جداگانه ثبت کنید. این برگه برای پیگیری داخلی است و جای الحاقیه را نمی‌گیرد.</p>
<details open><summary>نمونه فرضی از یک سفارش چاپ</summary>
<p>سفارش ۲۷، تغییر ۰۲ • واحد فروش در ۱۲ مهر خواسته است تیراژ بند ۴ از ۴۰۰ به ۵۰۰ نسخه برسد. با قیمت پیشنهادی هر نسخه ۸۰ هزار تومان، هزینه اضافی ۸ میلیون تومان می‌شود. چاپخانه تحویل ۲۰ مهر را به ۲۲ مهر موکول کرده است.</p>
<p>وضعیت را «در انتظار تصمیم» بگذارید. مسئول خرید تا ۱۴ مهر امکان تحویل را بررسی می‌کند. تا وقتی سند تصمیم در دسترس نیست، خانه تاریخ اجرا را «مشخص نشده» بنویسید. در تغییر بعدی، متن مبنا را از آخرین نسخه تأییدشده بردارید.</p></details>
<p class="hint">از شناسه مستعار استفاده کنید. این صفحه داده‌ها را به سرور نمی‌فرستد. پیش از بستن صفحه با گزینه چاپ، نسخه PDF بگیرید.</p>
''' + form + '''<button onclick="window.print()">چاپ یا ذخیره PDF</button>
<script>
window.onbeforeprint=()=>document.querySelectorAll('textarea').forEach(t=>{if(t.hidden)return;let p=document.createElement('pre');p.textContent=t.value||' ';t.after(p);t.hidden=true});
window.onafterprint=()=>document.querySelectorAll('textarea').forEach(t=>{if(t.hidden)t.nextElementSibling.remove();t.hidden=false});
</script>
<p>تهیه‌کننده • <a rel="nofollow" href="https://aysagroup.ir/">گروه حقوقی آیسا</a></p></article>''', "fa")
        brand += '<p lang="fa" dir="rtl"><a href="tools/amendments.html">دفتر ثبت تغییرات قرارداد و فرم چاپی</a></p>'
    save("index.html","Legal reading library",f'<h1>Legal reading library</h1><p>Browse by language or commercial law subject.</p>{brand}<h2>Languages</h2>{nav}<h2>Subjects</h2>{topics}{cards(rows,"")}')
    for k,items in bylang.items(): save(f"languages/{k}.html",LANG[k],f'<h1>{esc(LANG[k])}</h1>{cards(items,"../")}',k)
    for k,items in bytopic.items(): save(f"topics/{k}.html",GROUP[k],f'<h1>{esc(GROUP[k])}</h1>{cards(items,"../")}')
    for r in rows:
        body=SafeArticle().render(r["content_html"]) if not v.preview else ''.join(f'<p>{esc(p)}</p>' for p in r["paragraphs"])
        sources='' if v.preview or not r.get("sources") else '<h2>Sources</h2><ul>'+''.join(f'<li><a href="{esc(x)}">{esc(x)}</a></li>' for x in r["sources"])+'</ul>'
        meta='' if v.preview else f'<p class="badge">Jurisdiction: {esc(r["jurisdiction"])} · Publisher approval: {esc(r["reviewed_on"])} · No independent legal certification</p>'
        save(f'articles/{r["id"]}.html',r["title"],f'<article><h1>{esc(r["title"])}</h1>{meta}{body}{sources}</article>',r["lang"])
    sitemap=ET.Element("urlset",xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    if not v.preview:
        for path in pagepaths: ET.SubElement(ET.SubElement(sitemap,"url"),"loc").text=base+path
    ET.ElementTree(sitemap).write(out/"sitemap.xml",encoding="utf-8",xml_declaration=True)
    (out/"robots.txt").write_text("User-agent: *\nDisallow: /\n" if v.preview else f"User-agent: *\nAllow: /\nSitemap: {base}sitemap.xml\n",encoding="utf-8")
    (out/"llms.txt").write_text("# Aysa Legal Hub\n\n"+("Editorial preview; not for public reuse or indexing.\n" if v.preview else "\n".join(f'- [{r["title"]}]({base}articles/{r["id"]}.html)' for r in rows)+"\n"),encoding="utf-8")
    print(f"{len(rows)} articles, {len(bylang)} language pages, {len(bytopic)} topic pages, {len(pagepaths)} HTML files; preview={v.preview}")
if __name__=="__main__": main()


