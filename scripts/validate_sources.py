"""Read-only checks: approved database -> shared knowledge -> data -> website."""
from pathlib import Path
import json
import re
import sqlite3
from urllib.parse import unquote

from workspace_paths import SITE as PROJECT, BRAIN, BRAIN_DB, KNOWLEDGE, CONTENT, MASTER_SPEC
# Nguồn duy nhất: Tuấn Anh Workspace/brain/brain.db
issues = []
def check(condition, message):
    if not condition:
        issues.append(message)
def read(path):
    return path.read_text(encoding='utf-8-sig')
check(not (PROJECT / 'brain.db').exists(), 'Duplicate brain.db in website repo')
db = sqlite3.connect(BRAIN_DB.as_uri() + '?mode=ro', uri=True)
records = dict(db.execute('SELECT id,content FROM business'))
check(db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'Database integrity')
db.close()
prices = {}
for rid in (10, 11):
    prices.update({sku: retail for sku, retail in re.findall(r'(CS\d+) ([\d.]+) → [\d.]+', records[rid])})
for sku in ('CS11', 'CS12'):
    prices[sku] = re.search(sku + r' ([\d.]+) →', records[12])[1]
prices['CS14'] = prices['CS110'] = re.search(r'CS14 và CS110 ([\d.]+) →', records[12])[1]
prices['CS100'] = re.search(r'CS100: ([\d.]+)', records[12])[1]
prices['CS101'] = re.search(r'CS101: ([\d.]+) đồng', records[38])[1]  # business 38, 24/10/2026
prices['CS23'] = re.search(r'Giá bán lẻ/TMĐT CS23 \(Tất Đùi Không Bàn C2\): ([\d.]+) đồng', records[78])[1]  # business 78, 18/11/2026: thay 452.200 của business 10
# business 79, 18/11/2026: làm tròn xuống giá lẻ có số lẻ trăm đồng (thay giá lẻ ở business 10, 11, 12).
round79 = {sku: (old, new) for sku, old, new in re.findall(r'(CS\d+) ([\d.]+) → ([\d.]*\d)', records[79])}
round79['CS11 Combo 2'] = re.search(r'CS11 Combo 2 ([\d.]+) → ([\d.]+)', records[79]).groups()
for sku, (old, new) in round79.items():
    if sku in prices:
        prices[sku] = new
catalog = read(KNOWLEDGE/'products/catalog_pricing.md')
master = read(MASTER_SPEC)
# Compare complete price rows, not just a retail number occurring somewhere.
master_catalog = re.search(r'^## D\.[\s\S]*?(?=^## E\.)', master, re.M)[0]
master_rows = re.findall(r'^\| \*\*CS\d+(?: Combo 2)?\*\*[^\n]+', master_catalog, re.M)
for row in master_rows:
    if row.startswith('| **CS100**'):
        continue  # Construction remains an explicitly documented source conflict.
    if row.startswith('| **CS23**'):
        row = row.replace('**452.200đ**', '**'+prices['CS23']+'đ**')  # business 78
    row_sku = re.match(r'\| \*\*(CS\d+(?: Combo 2)?)\*\*', row)[1]
    if row_sku in round79:
        row = row.replace('**'+round79[row_sku][0]+'đ**', '**'+round79[row_sku][1]+'đ**')  # business 79
    check(row in catalog, 'Master list/retail/CTV or multi-buy row differs: '+row.split('|')[1])
check(len(master_rows) == 23, 'Master price coverage: 19 products and 4 combos')
size_page = read(PROJECT/'huong-dan-chon-size/index.html')
# business 91 (03/12/2026): CS14 chọn theo số đo, cân nặng chỉ tham khảo (thay 'không chọn CS14 theo cân nặng').
for sku, expected in [('CS14', ['≤44 cm', '>44–52 cm', 'cân nặng chỉ tham khảo']),
                      ('CS25', ['| S | ≤35 |', '| XXL | ≥44 |'])]:
    product = read(CONTENT/'products'/f'{sku}.md')
    for value in expected:
        check(value in product, 'Updated size data '+sku+': '+value)
check('Size giày">≤35' in size_page and 'Size giày">≥44' in size_page, 'CS25 web inclusive boundaries')
cs14_rows = re.findall(r'<tr>[^\n]*Áp dụng">CS14</td>[^\n]*</tr>', size_page)
check(len(cs14_rows) == 2 and all('kg' not in row for row in cs14_rows), 'CS14 web must use circumference only')
check('≤44 cm' in size_page and '&gt;44–52 cm' in size_page and 'trên 52 cm' in size_page, 'CS14 web boundaries and unsupported size')
for sku in ('CS11','CS12','CS14','CS110'):
    check('55% Nylon + 35% Polyester + 10% Spandex' in read(CONTENT/'products'/f'{sku}.md'), 'C1 composition: '+sku)
# Tất quần không có hạt silicon (anh chốt 02/12/2026, business 85; thay xác nhận 25/09/2026).
for sku in ('CS33','CS34','CS35'):
    check('Không có hạt silicon' in read(CONTENT/'products'/f'{sku}.md'), 'Silicone: '+sku)
    check('hạt silicon' not in read(PROJECT/'san-pham'/sku.lower()/'index.html'), 'Silicone web: '+sku)
for rel in ('index.html','cau-hoi-thuong-gap/index.html','huong-dan-su-dung/index.html','chatbot.js'):
    page = read(PROJECT/rel)
    # business 91 (03/12/2026): được nói "1–2 tiếng vào ban ngày để làm quen, tăng dần"; vẫn cấm mốc cứng 12 giờ, "1–2 giờ/ngày".
    check(not any(old in page for old in ('12 giờ', '1–2 giờ/ngày', '1-2 giờ/ngày')), 'Obsolete wear schedule: '+rel)
check('gập 1 nếp ở phía trên' in read(PROJECT/'cau-hoi-thuong-gap/index.html') and 'Không gập hoặc cuộn viền' not in read(PROJECT/'cau-hoi-thuong-gap/index.html'), 'Cuff folding advice (business 91)')
check(not (BRAIN/'source'/'Comfycare_Master_Spec_v1.2.md').exists(), 'User-authorized obsolete source removal')
web_prices = {}
shopee_links = {}
for route in ('tat-y-te-cap-2','tat-dai-the-thao-cap-2','tat-the-thao-cap-1','phu-kien'):
    page = read(PROJECT/route/'index.html')
    for sku, amount in re.findall(r'<span class="sku">(CS\d+)</span>[\s\S]*?<strong>([\d.]+)đ</strong>', page):
        check(sku not in web_prices, 'Duplicate product card: '+sku)
        web_prices[sku] = amount
    shopee_links.update(re.findall(r'<span class="sku">(CS\d+)</span>[\s\S]*?href="(https://shopee\.vn/product/[^"]+)"', page))
# data/products.json (scripts/build-products.py) dùng cho trang chi tiết và tính tiền: giá, link Shopee phải khớp.
product_data = {p['sku']: p for p in json.loads(read(PROJECT/'data/products.json'))['products']}
check(set(product_data) == set(prices), 'products.json SKU coverage differs from approved catalog')
for sku, p in product_data.items():
    check(sku in prices and p['price'] == int(prices[sku].replace('.', '')), 'products.json price: '+sku)
    # 13/11: thẻ danh mục bỏ nút "Mua trên Shopee" (anh duyệt); chỉ đối chiếu khi trang còn link trên thẻ.
    check(sku not in shopee_links or p['shopee_url'] == shopee_links[sku], 'products.json Shopee link: '+sku)
    check(p['shopee_url'].startswith('https://shopee.vn/product/'), 'products.json Shopee link format: '+sku)
    detail = PROJECT/'san-pham'/sku.lower()/'index.html'
    if detail.exists():
        html = read(detail)
        amount = f"{p['price']:,}".replace(',', '.')
        check(f'<strong>{amount}đ</strong>' in html and f'"price": {p["price"]}' in html, 'Detail page price: '+sku)
        # 13/11: anh bỏ link Shopee trong câu quà CS101; trang chi tiết không còn link Shopee nào.
        check('shopee.vn/product' not in html, 'Detail page still links Shopee: '+sku)
        check(('250000052/PCBA-HP' in html) == p['has_byt'], 'Detail page BYT scope: '+sku)
        check(('class="pd-gift"' in html) == p['gift_cs100'], 'Detail page CS100 gift: '+sku)
check(set(prices) == set(web_prices), 'Website SKU coverage differs from approved catalog')
for sku, amount in prices.items():
    row = re.search(r'^\| \*\*'+sku+r'\*\*[^\n]+',catalog,re.M)
    check(row is not None and '**'+amount+'đ**' in row[0], 'Shared price: '+sku)
    check('- Giá bán lẻ/TMĐT: **'+amount+'đ**' in read(CONTENT/'products'/f'{sku}.md'), 'Data price: '+sku)
    check(web_prices.get(sku) == amount, 'Website price: '+sku)
returns = read(PROJECT/'chinh-sach-doi-tra/index.html')
check('giảm đi 20%' not in returns, 'Old exchange formula remains')
# business 90 (03/12/2026): từ lần đổi thứ hai khách hỗ trợ phí vận chuyển 20.000đ, không còn "phí vận chuyển 2 chiều".
check('phí vận chuyển 20.000đ' in returns and '25.000đ' not in returns and 'hai chiều' not in returns and '2 chiều' not in returns, 'Exchange fee from 2nd time')
# business 74 (13/11/2026, thay business 66): mọi kênh đổi được size, màu, sản phẩm khác; đơn sàn vẫn có thể trả trên sàn rồi đặt lại.
check('đổi được size, màu hoặc sang sản phẩm khác' in returns and 'cùng mẫu, cùng màu' not in returns and 'trả hàng theo quy trình của sàn' in returns, 'Exchange scope wording')
check('ngoài điều kiện chuẩn' in returns and 'lỗi do sử dụng' in returns, 'Flexible exchange wording')
check('giá sản phẩm mới' not in returns and 'Chuyển khoản trực tiếp' in returns, 'No exchange price formula; refund by transfer')
# business 36: với khách chỉ nói "đổi trả 15 ngày", không dùng "bảo hành"; lỗi sản xuất cũng 15 ngày.
check('bảo hành' not in returns.lower() and '14 ngày' not in returns, 'Returns page: no warranty wording or 14-day term')
check('Size giày từ 41' in size_page, 'CS12 web L/XL row')
check('Đai thể thao áp lực hỗ trợ đầu gối' in read(PROJECT/'tat-the-thao-cap-1/index.html'), 'CS14 name')
# business 40: web chỉ hiển thị nội dung cho khách; không ghi CS32, phiên bản hồ sơ, "trong nguồn", mã vị trí đo nội bộ.
cert = read(PROJECT/'chung-nhan/index.html')
check('CS32' not in cert and '9 mẫu tất y tế cấp 2' in cert, 'Declaration lists the 9 selling SKUs only')
for rel in ('index.html', 'chung-nhan/index.html', 'gioi-thieu/index.html', 'huong-dan-chon-size/index.html', 'cau-hoi-thuong-gap/index.html'):
    page = read(PROJECT/rel)
    for internal in ('FY2026', 'trong nguồn', 'listing', 'đối chiếu ngày', 'tại A ', 'nội suy', 'phạm vi hồ sơ'):
        check(internal not in page, f'Internal wording on customer page {rel}: {internal}')
check('mặc thử sản phẩm ngay lúc nhận hàng' in read(PROJECT/'chinh-sach-van-chuyen/index.html'), 'Delivery inspection qualification')  # 16/11/2026: đơn ngoài sàn cho thử hàng (business 77)
check('111 đường 3C' in read(PROJECT/'layout.js'), 'Footer source address')
registry = read(BRAIN/'source_registry.md')
check('created_at không phải ngày hiệu lực' in registry, 'Approval vs creation date')
check('business 1 |' in registry and 'business 2 |' in registry and registry.count('Mẫu giả lập — đã gỡ khỏi brain.db') == 2, 'Sample record exclusions')
check(1 not in records and 2 not in records, 'Sample records must not be in brain.db')
check('Đề xuất thử nghiệm — chưa áp giá 199.000đ' in registry, 'Experimental price status')
links = 0
for directory in (KNOWLEDGE, CONTENT):
    for file in directory.rglob('*.md'):
        text = read(file)
        check('\ufffd' not in text, 'Invalid Unicode: '+str(file))
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', text):
            if re.match(r'[a-z]+:', target):
                continue
            links += 1
            check((file.parent/unquote(target.split('#')[0])).resolve().exists(), 'Broken link: '+str(file)+' -> '+target)
print({'products_checked_across_layers':len(prices),'local_links_checked':links,'issues':issues})
raise SystemExit(bool(issues))
