"""아마존 공개 상품 페이지에서 판매 순위(BSR)를 읽을 수 있는지 시험 (로그인 없음)."""
import re, sys, urllib.request
ISBN = sys.argv[1] if len(sys.argv) > 1 else "9798147009321"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
     "Accept-Language": "en-US,en;q=0.9", "Accept": "text/html"}
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30)
        return r.status, r.read().decode("utf-8", "ignore")
    except Exception as e:
        return getattr(e, "code", 0), ""
st, html = get(f"https://www.amazon.com/s?k={ISBN}&i=stripbooks")
print("search", st, len(html), "captcha" if "captcha" in html.lower() else "")
asins = sorted(set(re.findall(r'data-asin="([A-Z0-9]{10})"', html)) - {""})
print("asins", asins[:5])
for a in asins[:3]:
    st, p = get(f"https://www.amazon.com/dp/{a}")
    t = re.search(r'id="productTitle"[^>]*>\s*([^<]+)', p)
    rank = re.search(r'#([\d,]+) in Books', p)
    avail = re.search(r'id="availability"[\s\S]{0,300}?<span[^>]*>\s*([^<]+)', p)
    print(a, st, "captcha" if "captcha" in p.lower() else "", t and t.group(1).strip()[:60], rank and rank.group(1), avail and avail.group(1).strip())
