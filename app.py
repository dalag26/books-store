import unicodedata
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import requests
import io
import base64
import os
from datetime import datetime
import barcode
from barcode.writer import ImageWriter

st.set_page_config(page_title="مستودع الكتب", page_icon="📚", layout="wide")
st.markdown("""
<style>
div[data-testid="stHorizontalBlock"] button {
    font-size: 16px !important;
    font-weight: bold !important;
    padding: 12px 6px !important;
    border-radius: 8px !important;
    border: 1px solid #d0d5dd !important;
    transition: all 0.2s ease !important;
}
div[data-testid="stHorizontalBlock"] button:hover {
    background-color: #d6d9df !important;
    border-color: #8c929d !important;
    color: #000000 !important;
}
/* تصغير أزرار الشريط العلوي فقط لتطابق حجم اسم المستخدم */
div[data-testid="stHorizontalBlock"]:has(.top-bar-user) button {
    font-size: 13px !important;
    font-weight: normal !important;
    padding: 2px 10px !important;
    min-height: 28px !important;
    height: 28px !important;
    line-height: 1.2 !important;
}
</style>
""", unsafe_allow_html=True)

PROJECT_ID = "duwtjjmvznujvmerbpnw"
SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
SUPABASE_KEY = st.secrets["SUPABASE_KEY"].strip()
APP_URL = "https://streamlit.app"
HEADERS = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json", "Prefer": "return=representation"}

@st.cache_data(ttl=25)
def get_data(table, order=None):
    params = {"select": "*"}
    if order: params["order"] = order
    r = requests.get(f"{SUPABASE_URL}/rest/v1/{table}", params=params, headers=HEADERS)
    return pd.DataFrame(r.json()) if r.ok else pd.DataFrame()

def clear_cache():
    st.cache_data.clear()

def log_audit(username, action, details):
    try:
        requests.post(f"{SUPABASE_URL}/rest/v1/audit_logs", json={"username": username, "action": action, "details": details}, headers=HEADERS)
    except Exception:
        pass

def get_logo_html():
    df_set = get_data("settings")
    if not df_set.empty and "key" in df_set.columns:
        row = df_set[df_set["key"] == "app_logo"]
        if not row.empty and str(row.iloc[0]["value"]).strip():
            b64 = str(row.iloc[0]["value"]).strip()
            return f"<div style='text-align:right;'><img src='data:image/png;base64,{b64}' style='max-height:46px; max-width:110px; border-radius:6px; object-fit:contain;'></div>"
    # الشعار الافتراضي المدمج (أيقونة كتب + مستودع الكتب)
    return """
    <div style='display:inline-flex; align-items:center; gap:6px; background:linear-gradient(135deg,#1e3a8a,#2563eb); color:#fff; padding:5px 12px; border-radius:8px; font-weight:bold; font-size:13px; box-shadow:0 1px 3px rgba(0,0,0,0.12); white-space:nowrap;'>
        <span style='font-size:18px;'>📚</span>
        <span>مستودع الكتب</span>
    </div>
    """
def get_barcode(code):
    rv = io.BytesIO()
    barcode.get_barcode_class('code128')(str(code), writer=ImageWriter()).write(rv)
    return rv.getvalue()

if "user" not in st.session_state: st.session_state.user = None

if not st.session_state.user:
    st.title("🔒 تسجيل الدخول - مستودع الكتب")
    with st.form("login"):
        u = st.text_input("اسم المستخدم:")
        p = st.text_input("كلمة المرور:", type="password")
        if st.form_submit_button("دخول"):
            df_u = get_data("users")
            if not df_u.empty:
                m = df_u[(df_u["username"].astype(str).str.strip() == u.strip()) & (df_u["password"].astype(str).str.strip() == p.strip())]
                if not m.empty:
                    st.session_state.user = m.iloc[0].to_dict()
                    st.rerun()
            st.error("بيانات الدخول غير صحيحة!")
    st.stop()

user = st.session_state.user
role = user["role"]
roles_ar = {"admin": "أدمن", "user": "مستخدم", "viewer": "مشاهد"}

# --- شريط علوي مدمج (بيانات المستخدم + التاريخ + الأزرار + الشعار يميناً) ---
LOGO_PATH = "app_logo.png"
today_str = datetime.now().strftime("%Y/%m/%d")

if role == "admin":
    top_info, top_date, top_pw, top_logo_btn, top_out, top_spacer, top_logo = st.columns(
        [2.0, 1.3, 1.3, 1.1, 1.0, 2.3, 1.0], gap="small"
    )
else:
    top_info, top_date, top_pw, top_out, top_spacer, top_logo = st.columns(
        [2.0, 1.3, 1.3, 1.0, 3.4, 1.0], gap="small"
    )

with top_info:
    st.markdown(
        f"<div class='top-bar-user' style='font-size:13px; padding-top:4px; color:#555; white-space:nowrap;'>👤 <b>{user['username']}</b> ({roles_ar.get(role, role)})</div>",
        unsafe_allow_html=True
    )

with top_date:
    st.markdown(
        f"<div style='font-size:13px; padding-top:4px; color:#555; white-space:nowrap;'>📅 {today_str}</div>",
        unsafe_allow_html=True
    )

with top_pw:
    with st.popover("🔑 كلمة المرور", use_container_width=True):
        with st.form("chg_pw"):
            np1 = st.text_input("كلمة المرور الجديدة:", type="password")
            np2 = st.text_input("تأكيد كلمة المرور:", type="password")
            if st.form_submit_button("حفظ"):
                if np1.strip() and np1 == np2:
                    if requests.patch(f"{SUPABASE_URL}/rest/v1/users", params={"username": f"eq.{user['username']}"}, json={"password": np1.strip()}, headers=HEADERS).ok:
                        st.success("تم التغيير!")
                else:
                    st.error("غير متطابقتين!")

if role == "admin":
    with top_logo_btn:
        with st.popover("🖼️ الشعار", use_container_width=True):
            up_logo = st.file_uploader("اختر صورة الشعار (PNG / JPG):", type=["png", "jpg", "jpeg"], key="logo_up")
            if up_logo is not None:
                if st.button("💾 اعتماد الشعار", use_container_width=True):
                    b64_str = base64.b64encode(up_logo.getvalue()).decode("utf-8")
                    upsert_headers = {**HEADERS, "Prefer": "resolution=merge-duplicates,return=representation"}
                    r_logo = requests.post(f"{SUPABASE_URL}/rest/v1/settings", json={"key": "app_logo", "value": b64_str}, headers=upsert_headers)
                    if r_logo.ok:
                        clear_cache()
                        st.success("تم حفظ الشعار في قاعدة البيانات!")
                        st.rerun()
            if st.button("🔄 استعادة الشعار الافتراضي", use_container_width=True):
                requests.delete(f"{SUPABASE_URL}/rest/v1/settings", params={"key": "eq.app_logo"}, headers=HEADERS)
                clear_cache()
                st.rerun()

with top_out:
    if st.button("🚪 خروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

with top_logo:
    st.markdown(get_logo_html(), unsafe_allow_html=True)

st.markdown("<h4 style='text-align: center; margin-top: 0px; margin-bottom: 15px;'>📚 نظام إدارة مستودع الكتب</h4>", unsafe_allow_html=True)

df_books = get_data("books")
df_trans = get_data("transactions", "created_at.desc")

if not df_books.empty:
    df_books = df_books.sort_values(by="الكود").reset_index(drop=True)
    df_books["إجمالي النسخ"] = df_books["عدد الكراتين"] * df_books["الكمية داخل الكرتون"]
    df_books["القيمة الإجمالية"] = (df_books["إجمالي النسخ"] * df_books["سعر الكتاب"]).round(2)
    df_books["label"] = df_books["الكود"].astype(str) + " - " + df_books["اسم الكتاب"] + " (" + df_books["اللغة"].fillna("") + ")"

if not df_trans.empty and "status" not in df_trans.columns:
    df_trans["status"] = "approved"

langs = ["الكل"] + sorted(df_books["اللغة"].dropna().unique().tolist()) if not df_books.empty else ["الكل"]
sel_lang = st.selectbox("🌐 تصفية وتقرير حسب اللغة:", langs)

v_books = df_books[df_books["اللغة"] == sel_lang].copy() if (sel_lang != "الكل" and not df_books.empty) else df_books.copy()
v_trans = df_trans[df_trans["language"] == sel_lang].copy() if (sel_lang != "الكل" and not df_trans.empty) else df_trans.copy()

approved_trans = v_trans[v_trans["status"] == "approved"] if not v_trans.empty else pd.DataFrame()
pending_count = len(df_trans[df_trans["status"] == "pending"]) if not df_trans.empty else 0

curr_copies = int(v_books['إجمالي النسخ'].sum()) if not v_books.empty else 0
spent_copies = int(approved_trans['qty_out'].sum()) if not approved_trans.empty else 0
total_all_copies = curr_copies + spent_copies
dispense_pct = (spent_copies / total_all_copies * 100) if total_all_copies > 0 else 0.0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("إجمالي الكراتين", f"{int(v_books['عدد الكراتين'].sum()):,}" if not v_books.empty else "0")
c2.metric("إجمالي النسخ", f"{curr_copies:,}")
c3.metric("قيمة المخزون (ريال)", f"{float(v_books['القيمة الإجمالية'].sum()):,.2f}" if not v_books.empty else "0.00")
c4.metric("قيمة المنصرف المعتمد", f"{float(approved_trans['total_value'].sum()):,.2f}" if not approved_trans.empty else "0.00")
c5.metric("نسبة الصرف", f"{dispense_pct:.1f}%")

if role == "admin" and pending_count > 0:
    st.warning(f"🔔 يوجد لديك **{pending_count}** أمر صرف بانتظار موافقتك في قسم (اعتماد / تراجع الصرف).")
if not df_books.empty:
    # 1. قسم مستقل للكتب النافدة تماماً (0 كرتون)
    out_of_stock = df_books[df_books["عدد الكراتين"] == 0]
    if not out_of_stock.empty:
        with st.expander(f"🚨 كتب نفدت من المخزون تماماً (0 كرتون): يوجد ({len(out_of_stock)}) كتاب — اضغط للعرض"):
            st.dataframe(
                out_of_stock[["الكود", "اسم الكتاب", "اللغة", "عدد الكراتين", "إجمالي النسخ"]],
                use_container_width=True,
                hide_index=True
            )

    # 2. قسم مستقل للكتب منخفضة الرصيد (من 1 إلى 3 كراتين)
    low_stock = df_books[(df_books["عدد الكراتين"] > 0) & (df_books["عدد الكراتين"] <= 3)]
    if not low_stock.empty:
        with st.expander(f"📉 تنبيه انخفاض المخزون (1 إلى 3 كراتين): يوجد ({len(low_stock)}) كتاب — اضغط للعرض"):
            st.dataframe(
                low_stock[["الكود", "اسم الكتاب", "اللغة", "عدد الكراتين", "إجمالي النسخ"]],
                use_container_width=True,
                hide_index=True
            )
st.divider()

t_names = ["📦 الجرد والباركود", "📋 سجل المنصرفات"]
if role in ("user", "admin"): t_names += ["📤 طلب أمر صرف", "📥 توريد كميات", "➕ إضافة كتاب / استيراد"]
if role == "admin": t_names += ["✅ اعتماد / تراجع الصرف", "✏️ تعديل / حذف الكتب", "👥 إدارة المستخدمين"]

if "active_tab" not in st.session_state or st.session_state.active_tab not in t_names:
    st.session_state.active_tab = t_names[0]

nav_cols = st.columns(len(t_names), gap="small")
for i, name in enumerate(t_names):
    btn_type = "primary" if st.session_state.active_tab == name else "secondary"
    if nav_cols[i].button(name, key=f"nav_{i}", use_container_width=True, type=btn_type):
        st.session_state.active_tab = name
        st.rerun()

st.divider()

if st.session_state.active_tab == "📦 الجرد والباركود":
    st.caption("💡 للبحث الفوري دون ضغط Enter: مرر الفأرة فوق الجدول واضغط أيقونة العدسة 🔍 في أعلى يمين الجدول.")
    col_s1, col_s2 = st.columns([3, 1.2])
    with col_s1:
        search = st.text_input("🔍 أو اكتب هنا واضغط Enter للبحث في كامل الجدول:", key="s_live")
    with col_s2:
        st.write("")
        st.write("")
        hide_zero = st.checkbox("☑️ إخفاء الكتب النافدة (رصيد 0)", value=False, key="chk_hide_zero")

    f_df = v_books.drop(columns=["label"], errors="ignore").copy()
    if hide_zero and not f_df.empty:
        f_df = f_df[f_df["عدد الكراتين"] > 0]
    if search and not f_df.empty:
        f_df = f_df[f_df.astype(str).apply(lambda x: x.str.contains(search, case=False, na=False)).any(axis=1)]

    st.dataframe(f_df, use_container_width=True, hide_index=True)

    if not f_df.empty:
        col_a, col_b = st.columns([1, 2.5])
        with col_a:
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine='openpyxl') as w:
                f_df.to_excel(w, index=False)
            st.download_button(f"📥 تحميل تقرير ({sel_lang})", buf.getvalue(), f"تقرير_{sel_lang}.xlsx")

        with col_b:
            with st.expander("🏷️ عرض وطباعة الباركود (فردي أو جماعي A4)"):
                bc_mode = st.radio("نوع الطباعة:", ["كتاب واحد", "طباعة جماعية لعدة كتب (صفحة A4)"], horizontal=True, key="bc_mode")
                if bc_mode == "كتاب واحد":
                    sel_bc = st.selectbox("اختر الكتاب:", (f_df["الكود"].astype(str) + " - " + f_df["اسم الكتاب"]).tolist())
                    code_bc = sel_bc.split(" - ")[0]
                    img_bc = get_barcode(code_bc)
                    st.image(img_bc, width=220)
                    st.download_button("⬇️ تحميل الباركود", img_bc, f"barcode_{code_bc}.png", "image/png")
                else:
                    opts_bc = (f_df["الكود"].astype(str) + " - " + f_df["اسم الكتاب"]).tolist()
                    sel_multi_bc = st.multiselect("اختر الكتب لطباعة ملصقاتها دفعة واحدة:", opts_bc, default=opts_bc[:min(6, len(opts_bc))])
                    if sel_multi_bc:
                        cards_html = ""
                        for item_bc in sel_multi_bc:
                            c_code, c_name = item_bc.split(" - ", 1)
                            b64_img = base64.b64encode(get_barcode(c_code)).decode("utf-8")
                            cards_html += f"""
                            <div style="border:1px dashed #666; border-radius:6px; padding:8px; text-align:center; width:30%; display:inline-block; margin:1%; box-sizing:border-box; page-break-inside:avoid;">
                                <div style="font-size:12px; font-weight:bold; margin-bottom:4px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{c_name}</div>
                                <img src="data:image/png;base64,{b64_img}" style="max-width:100%; height:55px;">
                            </div>
                            """
                        a4_html = f"""
                        <div dir="rtl" style="font-family:Arial,sans-serif; background:#fff; padding:10px;">
                            <div class="no-print" style="text-align:center; margin-bottom:10px;">
                                <button onclick="window.print()" style="background:#1f77b4; color:#fff; border:none; padding:8px 20px; border-radius:6px; cursor:pointer; font-size:14px;">🖨️ طباعة ملصقات A4</button>
                            </div>
                            <div>{cards_html}</div>
                        </div>
                        <style>@media print {{ .no-print {{ display:none !important; }} }}</style>
                        """
                        components.html(a4_html, height=340, scrolling=True)

    with st.expander("📄 معاينة وطباعة تقرير الجرد الرسمي (PDF)", expanded=True):
          col_name = next((c for c in f_df.columns if "اسم" in str(c)), None)
          col_code = next((c for c in f_df.columns if "كود" in str(c) or "رمز" in str(c)), None)
          col_cap = next((c for c in f_df.columns if ("سعة" in str(c) or "تعبئة" in str(c) or "كرتون" in str(c)) and "عدد" not in str(c)), None)
          col_price = next((c for c in f_df.columns if "سعر" in str(c)), None)
          col_cartons = next((c for c in f_df.columns if "عدد الكراتين" in str(c) or "كراتين" in str(c)), None)
    
          book_rows = []
          tot_cartons = 0
          tot_copies = 0
          tot_value = 0.0
    
          for idx, (_, r) in enumerate(f_df.iterrows(), start=1):
            b_name = str(r[col_name]) if col_name and pd.notna(r[col_name]) else ""
            b_code = str(r[col_code]) if col_code and pd.notna(r[col_code]) else ""
            cap_val = pd.to_numeric(r[col_cap], errors="coerce") if col_cap else 0
            cap_val = 0 if pd.isna(cap_val) else int(round(cap_val))
            price_val = pd.to_numeric(r[col_price], errors="coerce") if col_price else 0.0
            price_val = 0.0 if pd.isna(price_val) else float(price_val)
            cartons_val = pd.to_numeric(r[col_cartons], errors="coerce") if col_cartons else 0
            cartons_val = 0 if pd.isna(cartons_val) else int(round(cartons_val))
    
            copies_val = int(cap_val * cartons_val)
            row_val = float(copies_val * price_val)
    
            tot_cartons += cartons_val
            tot_copies += copies_val
            tot_value += row_val
    
            book_rows.append(f"""
            <tr>
              <td>{idx}</td>
              <td style="text-align:right; padding-right:5px;">{b_name}</td>
              <td>{b_code}</td>
              <td>{cap_val:,}</td>
              <td>{price_val:,.2f}</td>
              <td>{cartons_val:,}</td>
              <td>{copies_val:,}</td>
              <td>{row_val:,.2f}</td>
            </tr>
            """)
    
          today_str = pd.Timestamp.now().strftime("%Y/%m/%d")
          lang_label = "لجميع اللغات" if str(sel_lang).strip() in ("الكل", "جميع اللغات", "") else f"للغة ({sel_lang})"
          base_title = f"جرد الكتب بتاريخ {today_str} {lang_label}"
    
          signatures_html = """
          <table class="sig-table" style="width: 100%; border-collapse: collapse; text-align: center; margin-top: 22px; font-family: Arial, sans-serif; font-size: 13pt; page-break-inside: avoid;">
            <tr>
              <td style="width: 20%;">
                <strong>عضو اللجنة</strong><br><br>
                الاسم: ................<br><br>
                التوقيع: ...............
              </td>
              <td style="width: 20%;">
                <strong>عضو اللجنة</strong><br><br>
                الاسم: ................<br><br>
                التوقيع: ...............
              </td>
              <td style="width: 20%;">
                <strong>عضو اللجنة</strong><br><br>
                الاسم: ................<br><br>
                التوقيع: ...............
              </td>
              <td style="width: 20%;">
                <strong>عضو اللجنة</strong><br><br>
                الاسم: ................<br><br>
                التوقيع: ...............
              </td>
              <td style="width: 20%;">
                <strong>رئيس اللجنة</strong><br><br>
                الاسم: ................<br><br>
                التوقيع: ...............
              </td>
            </tr>
          </table>
          """
    
          ROWS_PER_PAGE = 24
          chunks = [book_rows[i:i + ROWS_PER_PAGE] for i in range(0, len(book_rows), ROWS_PER_PAGE)]
          if not chunks:
            chunks = [[]]
    
          total_pages = len(chunks)
          pages_html = ""
    
          for p_idx, chunk in enumerate(chunks):
            is_first = (p_idx == 0)
            is_last = (p_idx == total_pages - 1)
            page_title = base_title if is_first else f"يتبع: {base_title}"
    
            if not is_last:
              footer_row_html = """
              <tr style="background: #f8f9fa; font-weight: bold;">
                <td colspan="8" style="border: 1px solid #000; padding: 3px 4px; text-align: center;">يتبع / تتمة</td>
              </tr>
              """
            else:
              footer_row_html = f"""
              <tr style="background: #f2f2f2; font-weight: bold;">
                <td colspan="5" style="border: 1px solid #000; padding: 2px 4px;">الإجمالي</td>
                <td style="border: 1px solid #000; padding: 2px 3px;">{tot_cartons:,}</td>
                <td style="border: 1px solid #000; padding: 2px 3px;">{tot_copies:,}</td>
                <td style="border: 1px solid #000; padding: 2px 3px;">{tot_value:,.2f}</td>
              </tr>
              """
    
            pages_html += f"""
            <div class="print-page">
              <h3 style="text-align: center; font-family: Arial, sans-serif; font-size: 14pt; font-weight: bold; margin: 0 0 10px 0;">
                {page_title}
              </h3>
    
              <table class="inv-table" style="width: 100%; table-layout: fixed; border-collapse: collapse; text-align: center; font-family: Arial, sans-serif; font-size: 13pt;">
                <thead>
                  <tr style="background: #e9ecef; font-weight: bold;">
                    <th style="width: 6%;">تسلسل</th>
                    <th style="width: 33%;">اسم الكتاب</th>
                    <th style="width: 10%;">الكود</th>
                    <th style="width: 9%;">سعة الكرتون</th>
                    <th style="width: 9%;">سعر الكتاب</th>
                    <th style="width: 9%;">عدد الكراتين</th>
                    <th style="width: 11%;">مجموع النسخ</th>
                    <th style="width: 13%;">القيمة الإجمالية</th>
                  </tr>
                </thead>
                <tbody>
                  {''.join(chunk)}
                  {footer_row_html}
                </tbody>
              </table>
    
              {signatures_html}
            </div>
            """
    
          inv_pdf_html = f"""
          <div dir="rtl" style="font-family: Arial, sans-serif; font-size: 13pt; background: #fff; color: #000; padding: 10px;">
            <div class="no-print" style="text-align: center; margin-bottom: 12px;">
              <button onclick="window.print()" style="background: #1f77b4; color: #fff; border: none; padding: 9px 22px; border-radius: 6px; cursor: pointer; font-family: Arial, sans-serif; font-size: 13pt; font-weight: bold;">
                🖨️ طباعة / حفظ تقرير الجرد (PDF)
              </button>
            </div>
            {pages_html}
          </div>
          <style>
            .inv-table th {{
              border: 1px solid #000;
              padding: 3px 2px;
              line-height: 1.15;
              white-space: normal;
              word-wrap: break-word;
              overflow-wrap: break-word;
              vertical-align: middle;
            }}
            .inv-table td {{
              border: 1px solid #000;
              padding: 2px 3px;
              line-height: 1.15;
              word-wrap: break-word;
            }}
            .sig-table td {{ border: none !important; padding: 4px; vertical-align: top; line-height: 1.25; }}
            .print-page {{ padding-top: 40mm; border-bottom: 2px dashed #bbb; margin-bottom: 20px; padding-bottom: 12px; }}
            .print-page:last-child {{ border-bottom: none; margin-bottom: 0; }}
            @page {{ size: A4 portrait; margin: 40mm 10mm 10mm 10mm; }}
            @media print {{
              .no-print {{ display: none !important; }}
              body {{ margin: 0; padding: 0; }}
              .print-page {{
                padding-top: 0 !important;
                border-bottom: none !important;
                margin-bottom: 0 !important;
                padding-bottom: 0 !important;
                page-break-after: always;
                break-after: page;
              }}
              .print-page:last-child {{
                page-break-after: auto;
                break-after: auto;
              }}
            }}
          </style>
          """
          components.html(inv_pdf_html, height=700, scrolling=True)
        
with st.expander("📊 معاينة وطباعة تقرير الجرد الإجمالي حسب اللغات (PDF)", expanded=False):
    col_lang_all = next((c for c in df_books.columns if "لغة" in str(c)), "اللغة")
    col_cap_all = next((c for c in df_books.columns if ("سعة" in str(c) or "تعبئة" in str(c) or "كرتون" in str(c)) and "عدد" not in str(c)), None)
    col_price_all = next((c for c in df_books.columns if "سعر" in str(c)), None)
    col_cartons_all = next((c for c in df_books.columns if "عدد الكراتين" in str(c) or "كراتين" in str(c)), None)

    temp_df = df_books.copy()
    temp_df["_lang"] = temp_df[col_lang_all].fillna("غير محدد").astype(str).str.strip()
    temp_df.loc[temp_df["_lang"] == "", "_lang"] = "غير محدد"

    cap_s = pd.to_numeric(temp_df[col_cap_all], errors="coerce").fillna(0).round().astype(int) if col_cap_all else 0
    price_s = pd.to_numeric(temp_df[col_price_all], errors="coerce").fillna(0.0).astype(float) if col_price_all else 0.0
    cartons_s = pd.to_numeric(temp_df[col_cartons_all], errors="coerce").fillna(0).round().astype(int) if col_cartons_all else 0

    temp_df["_cartons"] = cartons_s
    temp_df["_copies"] = (cap_s * cartons_s).astype(int)
    temp_df["_value"] = temp_df["_copies"] * price_s

    lang_summary = temp_df.groupby("_lang", as_index=False, sort=False).agg(
      cartons=("_cartons", "sum"),
      copies=("_copies", "sum"),
      value=("_value", "sum")
    )

    sum_rows_html = ""
    for idx, (_, r) in enumerate(lang_summary.iterrows(), start=1):
      sum_rows_html += f"""
      <tr>
        <td>{idx}</td>
        <td style="font-weight: bold;">{r['_lang']}</td>
        <td>{int(r['cartons']):,}</td>
        <td>{int(r['copies']):,}</td>
        <td>{float(r['value']):,.2f}</td>
      </tr>
      """

    grand_cartons = int(lang_summary["cartons"].sum())
    grand_copies = int(lang_summary["copies"].sum())
    grand_value = float(lang_summary["value"].sum())
    today_sum_str = pd.Timestamp.now().strftime("%Y/%m/%d")

    summary_pdf_html = f"""
    <div dir="rtl" style="font-family: Arial, sans-serif; font-size: 13pt; background: #fff; color: #000; padding: 4px;">
      <div class="no-print" style="text-align: center; margin-bottom: 15px;">
        <button onclick="window.print()" style="background: #198754; color: #fff; border: none; padding: 10px 24px; border-radius: 6px; cursor: pointer; font-family: Arial, sans-serif; font-size: 14pt; font-weight: bold;">
          🖨️ طباعة / حفظ تقرير الجرد الإجمالي (PDF)
        </button>
      </div>

      <div class="print-page">
        <h3 style="text-align: center; font-family: Arial, sans-serif; font-size: 16pt; font-weight: bold; margin: 0 0 18px 0;">
          تقرير الجرد الإجمالي للكتب بتاريخ {today_sum_str}
        </h3>

        <table class="sum-table" style="width: 100%; border-collapse: collapse; text-align: center; font-family: Arial, sans-serif; font-size: 14pt;">
          <thead>
            <tr style="background: #e9ecef; font-weight: bold;">
              <th style="width: 8%;">م</th>
              <th style="width: 30%;">اللغة</th>
              <th style="width: 18%;">عدد الكراتين</th>
              <th style="width: 20%;">مجموع النسخ</th>
              <th style="width: 24%;">القيمة الإجمالية</th>
            </tr>
          </thead>
          <tbody>
            {sum_rows_html}
            <tr style="background: #f2f2f2; font-weight: bold;">
              <td colspan="2">الإجمالي الكلي</td>
              <td>{grand_cartons:,}</td>
              <td>{grand_copies:,}</td>
              <td>{grand_value:,.2f}</td>
            </tr>
          </tbody>
        </table>

        <table class="sig-table" style="width: 100%; border-collapse: collapse; margin-top: 45px; font-family: Arial, sans-serif; font-size: 14pt; page-break-inside: avoid;">
          <tr>
            <td style="width: 60%;"></td>
            <td style="width: 40%; text-align: center;">
              <strong>مسؤول المستودع</strong><br><br>
              الاسم: أحمد علي دعلاج<br><br>
              التوقيع: .............................
            </td>
          </tr>
        </table>
      </div>
    </div>
    <style>
      .sum-table th, .sum-table td {{
        border: 1px solid #000;
        padding: 2px 8px;
        line-height: 1.3;
      }}
      .sig-table td {{ border: none !important; padding: 4px; }}
      .print-page {{ padding-top: 40mm; }}
      @page {{ size: A4 portrait; margin: 40mm 12mm 12mm 12mm; }}
      @media print {{
        .no-print {{ display: none !important; }}
        body {{ margin: 0; padding: 0; }}
        .print-page {{ padding-top: 0 !important; }}
      }}
    </style>
    """
    components.html(summary_pdf_html, height=580, scrolling=True)
        
if "سجل المنصرفات" in st.session_state.active_tab:
    st.subheader(f"📋 تقارير وسجل المنصرفات ({sel_lang})")
    if not v_trans.empty:
        disp_trans = v_trans.copy()
        disp_trans["dt_التاريخ"] = pd.to_datetime(disp_trans["created_at"], errors="coerce")
        disp_trans["السنة"] = disp_trans["dt_التاريخ"].dt.year.fillna(0).astype(int)
        disp_trans["الشهر"] = disp_trans["dt_التاريخ"].dt.month.fillna(0).astype(int)
        months_ar = {
            1: "01 - يناير", 2: "02 - فبراير", 3: "03 - مارس", 4: "04 - أبريل",
            5: "05 - مايو", 6: "06 - يونيو", 7: "07 - يوليو", 8: "08 - أغسطس",
            9: "09 - سبتمبر", 10: "10 - أكتوبر", 11: "11 - نوفمبر", 12: "12 - ديسمبر"
        }
        col_y, col_m = st.columns(2)
        with col_y: 
            years_list = ["الكل"] + sorted([int(y) for y in disp_trans["السنة"].unique() if y > 0], reverse=True)
            sel_year = st.selectbox("اختر السنة", years_list, key="rep_year")
        with col_m:
            sel_month_label = st.selectbox("اختر الشهر", ["الكل"] + list(months_ar.values()), key="rep_month")
        rep_df = disp_trans.copy()
        if sel_year != "الكل":
            rep_df = rep_df[rep_df["السنة"] == sel_year]
        if sel_month_label != "الكل":
            m_num = int(sel_month_label.split(" - ")[0])
            rep_df = rep_df[rep_df["الشهر"] == m_num]
        app_rep = rep_df[rep_df["status"] == "approved"].copy()
        tot_c_rep = int(app_rep['cartons_out'].sum()) if not app_rep.empty else 0
        tot_q_rep = int(app_rep['qty_out'].sum()) if not app_rep.empty else 0
        tot_v_rep = float(app_rep['total_value'].sum()) if not app_rep.empty else 0.0

        m1, m2, m3 = st.columns(3)
        m1.metric("إجمالي الكراتين المنصرفة", f"{tot_c_rep:,}")
        m2.metric("إجمالي النسخ المنصرفة", f"{tot_q_rep:,}")
        m3.metric("إجمالي القيمة المنصرفة (ريال)", f"{tot_v_rep:,.2f}")

        # --- قسم معاينة وطباعة تقرير PDF الرسمي ---
        with st.expander("🖨️ معاينة وطباعة تقرير PDF الرسمي (خط Arial حجم 14)", expanded=False):
            m_title = sel_month_label.split(" - ")[1] if " - " in sel_month_label else "جميع الأشهر"
            y_title = str(sel_year) if sel_year != "الكل" else "جميع الأعوام"
            lang_note = f" (اللغة: {sel_lang})" if sel_lang != "الكل" else ""
            header_title = f"تقرير المنصرف من الكتب لشهر {m_title} وعام {y_title}{lang_note}"

        pdf_rows = ""
        if not app_rep.empty:
                for idx_p, (_, r_p) in enumerate(app_rep.iterrows(), 1):
                    d_p = str(r_p.get("created_at", ""))[:10]
                    pdf_rows += f"""
                    <tr>
                        <td style="padding: 8px;">{idx_p}</td>
                        <td style="padding: 8px; white-space: nowrap;">{d_p}</td>
                        <td style="padding: 8px; text-align: right;">{r_p['book_name']}</td>
                        <td style="padding: 8px;">{r_p.get('language', '')}</td>
                        <td style="padding: 8px;">{r_p['cartons_out']}</td>
                        <td style="padding: 8px;">{r_p['qty_out']}</td>
                        <td style="padding: 8px;">{float(r_p['total_value']):,.2f}</td>
                        <td style="padding: 8px;">{r_p.get('recipient', '')}</td>
                    </tr>
                    """
    else:
                pdf_rows = "<tr><td colspan='8' style='padding: 15px;'>لا توجد عمليات منصرفة معتمدة في هذه الفترة</td></tr>"

    report_html = f"""
            <div dir="rtl" style="font-family: Arial, sans-serif; font-size: 14px; color: #000; background: #fff; padding: 25px; border: 1px solid #ccc;">
                <div style="text-align: center; border-bottom: 2px solid #000; padding-bottom: 12px; margin-bottom: 20px;">
                    <h2 style="font-family: Arial, sans-serif; font-size: 20px; margin: 0;">{header_title}</h2>
                </div>

                <table style="width: 100%; border-collapse: collapse; text-align: center; font-family: Arial, sans-serif; font-size: 14px;" border="1">
                    <thead style="background-color: #f0f2f6;">
                        <tr>
                            <th style="padding: 8px;">م</th>
                            <th style="padding: 8px; white-space: nowrap;">التاريخ</th>
                            <th style="padding: 8px;">اسم الكتاب</th>
                            <th style="padding: 8px;">اللغة</th>
                            <th style="padding: 8px;">الكراتين</th>
                            <th style="padding: 8px;">النسخ</th>
                            <th style="padding: 8px;">القيمة (ريال)</th>
                            <th style="padding: 8px;">الجهة المستلمة</th>
                        </tr>
                    </thead>
                    <tbody>
                        {pdf_rows}
                        <tr style="background-color: #f8f9fa; font-weight: bold;">
                            <td colspan="4" style="padding: 10px;">الإجمالي الكلي للفترة</td>
                            <td style="padding: 10px;">{tot_c_rep:,}</td>
                            <td style="padding: 10px;">{tot_q_rep:,}</td>
                            <td style="padding: 10px;">{tot_v_rep:,.2f}</td>
                            <td style="padding: 10px;">-</td>
                        </tr>
                    </tbody>
                </table>

          
           

                <div style="display: flex; justify-content: space-between; margin-top: 50px; padding: 0 30px; font-family: Arial, sans-serif; font-size: 14px;">
                    <div style="text-align: center;">
                        <b>مسؤول المستودع</b><br><br>
                        الاسم: ..............................<br><br>
                        التوقيع: .............................
                    </div>
                    <div style="text-align: center;">
                        <b>اعتماد الإدارة</b><br><br>
                        الاسم: ..............................<br><br>
                        التوقيع: .............................
                    </div>
                </div>

                <div class="no-print" style="text-align: center; margin-top: 25px;">
                    <button onclick="window.print()" style="background: #1f77b4; color: white; border: none; padding: 10px 25px; font-family: Arial, sans-serif; font-size: 15px; border-radius: 6px; cursor: pointer;">
                        🖨️ طباعة أو حفظ كملف PDF
                    </button>
                </div>
            </div>
            <style>
                @media print {{
                    .no-print {{ display: none !important; }}
                    body {{ margin: 0; padding: 0; }}
                }}
            </style>
                """
                calc_h = 420 + (len(app_rep) * 38)
                components.html(report_html, height=min(calc_h, 900), scrolling=True)
            with st.expander("📊 معاينة وطباعة تقرير المنصرف الإجمالي حسب اللغات (PDF)", expanded=False):
                books_all = df_books.copy() if not df_books.empty else pd.DataFrame(columns=["اللغة", "عدد الكراتين"])
                if not books_all.empty:
                    books_all["_lang"] = books_all["اللغة"].fillna("غير محدد").astype(str).str.strip()
                    books_all.loc[books_all["_lang"] == "", "_lang"] = "غير محدد"
                    books_all["_cur_cartons"] = pd.to_numeric(books_all["عدد الكراتين"], errors="coerce").fillna(0).round().astype(int)
                    cur_by_lang = books_all.groupby("_lang", as_index=False, sort=False)["_cur_cartons"].sum()
                else:
                    cur_by_lang = pd.DataFrame(columns=["_lang", "_cur_cartons"])

            all_tr = df_trans.copy() if not df_trans.empty else pd.DataFrame()
            if not all_tr.empty:
                if "status" in all_tr.columns:
                    all_tr = all_tr[all_tr["status"] == "approved"].copy()
                all_tr["_lang"] = all_tr["language"].fillna("غير محدد").astype(str).str.strip()
                all_tr.loc[all_tr["_lang"] == "", "_lang"] = "غير محدد"
                dt_s = pd.to_datetime(all_tr["created_at"], errors="coerce")
                if getattr(dt_s.dt, "tz", None) is not None:
                    dt_s = dt_s.dt.tz_localize(None)
                all_tr["_dt"] = dt_s
                all_tr["_c_out"] = pd.to_numeric(all_tr["cartons_out"], errors="coerce").fillna(0).round().astype(int)
                all_tr["_q_out"] = pd.to_numeric(all_tr["qty_out"], errors="coerce").fillna(0).round().astype(int)
                all_tr["_v_out"] = pd.to_numeric(all_tr["total_value"], errors="coerce").fillna(0.0).astype(float)

            has_year = (sel_year != "الكل")
            has_month = (sel_month_label != "الكل")
            m_num_rep = int(sel_month_label.split(" - ")[0]) if has_month else None
            m_name_rep = sel_month_label.split(" - ")[1] if has_month else ""

            if all_tr.empty:
                period_tr = pd.DataFrame(columns=["_lang", "_c_out", "_q_out", "_v_out"])
                after_tr = pd.DataFrame(columns=["_lang", "_c_out"])
            else:
                if has_year and has_month:
                    p_start = pd.Timestamp(year=int(sel_year), month=m_num_rep, day=1)
                    p_end = p_start + pd.DateOffset(months=1)
                    period_tr = all_tr[(all_tr["_dt"] >= p_start) & (all_tr["_dt"] < p_end)]
                    after_tr = all_tr[all_tr["_dt"] >= p_end]
                elif has_year and not has_month:
                    p_start = pd.Timestamp(year=int(sel_year), month=1, day=1)
                    p_end = pd.Timestamp(year=int(sel_year) + 1, month=1, day=1)
                    period_tr = all_tr[(all_tr["_dt"] >= p_start) & (all_tr["_dt"] < p_end)]
                    after_tr = all_tr[all_tr["_dt"] >= p_end]
                elif not has_year and has_month:
                    period_tr = all_tr[all_tr["_dt"].dt.month == m_num_rep]
                    after_tr = pd.DataFrame(columns=["_lang", "_c_out"])
                else:
                    period_tr = all_tr
                    after_tr = pd.DataFrame(columns=["_lang", "_c_out"])

            p_grp = period_tr.groupby("_lang", as_index=False).agg(
                disp_cartons=("_c_out", "sum"),
                disp_copies=("_q_out", "sum"),
                disp_value=("_v_out", "sum")
            ) if not period_tr.empty else pd.DataFrame(columns=["_lang", "disp_cartons", "disp_copies", "disp_value"])

            a_grp = after_tr.groupby("_lang", as_index=False).agg(
                after_cartons=("_c_out", "sum")
            ) if not after_tr.empty else pd.DataFrame(columns=["_lang", "after_cartons"])

            merged_rep = pd.merge(cur_by_lang, p_grp, on="_lang", how="outer")
            merged_rep = pd.merge(merged_rep, a_grp, on="_lang", how="left")
            merged_rep["_cur_cartons"] = merged_rep["_cur_cartons"].fillna(0).astype(int)
            merged_rep["disp_cartons"] = merged_rep["disp_cartons"].fillna(0).astype(int)
            merged_rep["disp_copies"] = merged_rep["disp_copies"].fillna(0).astype(int)
            merged_rep["disp_value"] = merged_rep["disp_value"].fillna(0.0).astype(float)
            merged_rep["after_cartons"] = merged_rep["after_cartons"].fillna(0).astype(int)

            merged_rep["rem_cartons"] = merged_rep["_cur_cartons"] + merged_rep["after_cartons"]
            merged_rep["actual_cartons"] = merged_rep["rem_cartons"] + merged_rep["disp_cartons"]

            exp_rows_html = ""
            for idx, (_, r) in enumerate(merged_rep.iterrows(), start=1):
                act_c = int(r["actual_cartons"])
                dsp_c = int(r["disp_cartons"])
                rem_c = int(r["rem_cartons"])
                dsp_q = int(r["disp_copies"])
                dsp_v = float(r["disp_value"])
                pct_c = (dsp_c / act_c * 100.0) if act_c > 0 else 0.0

                exp_rows_html += f"""
                <tr>
                  <td>{idx}</td>
                  <td style="font-weight: bold;">{r['_lang']}</td>
                  <td>{act_c:,}</td>
                  <td>{dsp_c:,}</td>
                  <td>{rem_c:,}</td>
                  <td>{dsp_q:,}</td>
                  <td>{pct_c:.1f}%</td>
                  <td>{dsp_v:,.2f}</td>
                </tr>
                """

            tot_act_c = int(merged_rep["actual_cartons"].sum())
            tot_dsp_c = int(merged_rep["disp_cartons"].sum())
            tot_rem_c = int(merged_rep["rem_cartons"].sum())
            tot_dsp_q = int(merged_rep["disp_copies"].sum())
            tot_dsp_v = float(merged_rep["disp_value"].sum())
            tot_pct_c = (tot_dsp_c / tot_act_c * 100.0) if tot_act_c > 0 else 0.0

            if has_year and has_month:
                exp_rep_title = f"تقرير المنصرف الإجمالي من الكتب لشهر {m_name_rep} لعام {sel_year}"
            elif has_year:
                exp_rep_title = f"تقرير المنصرف الإجمالي من الكتب لعام {sel_year}"
            elif has_month:
                exp_rep_title = f"تقرير المنصرف الإجمالي من الكتب لشهر {m_name_rep} (جميع الأعوام)"
            else:
                exp_rep_title = "تقرير المنصرف الإجمالي من الكتب (جميع الأعوام والأشهر)"

            exp_summary_pdf_html = f"""
            <div dir="rtl" style="font-family: Arial, sans-serif; font-size: 14pt; background: #fff; color: #000; padding: 6px;">
              <div class="no-print" style="text-align: center; margin-bottom: 14px;">
                <button onclick="window.print()" style="background: #198754; color: #fff; border: none; padding: 10px 24px; border-radius: 6px; cursor: pointer; font-family: Arial, sans-serif; font-size: 14pt; font-weight: bold;">
                  🖨️ طباعة / حفظ تقرير المنصرف الإجمالي (PDF)
                </button>
              </div>

              <div class="print-page">
                <h3 style="text-align: center; font-family: Arial, sans-serif; font-size: 16pt; font-weight: bold; margin: 0 0 16px 0;">
                  {exp_rep_title}
                </h3>

                <table class="exp-sum-table" style="width: 100%; table-layout: fixed; border-collapse: collapse; text-align: center; font-family: Arial, sans-serif; font-size: 14pt;">
                  <thead>
                    <tr style="background: #e9ecef; font-weight: bold;">
                      <th style="width: 5%;">م</th>
                      <th style="width: 16%;">اللغة</th>
                      <th style="width: 13%;">عدد الكراتين الفعلي</th>
                      <th style="width: 13%;">عدد الكراتين المنصرفة</th>
                      <th style="width: 13%;">الكراتين المتبقية</th>
                      <th style="width: 14%;">مجموع النسخ المنصرفة</th>
                      <th style="width: 11%;">نسبة الصرف</th>
                      <th style="width: 15%;">قيمة المنصرف</th>
                    </tr>
                  </thead>
                  <tbody>
                    {exp_rows_html}
                    <tr style="background: #f2f2f2; font-weight: bold;">
                      <td colspan="2">الإجمالي</td>
                      <td>{tot_act_c:,}</td>
                      <td>{tot_dsp_c:,}</td>
                      <td>{tot_rem_c:,}</td>
                      <td>{tot_dsp_q:,}</td>
                      <td>{tot_pct_c:.1f}%</td>
                      <td>{tot_dsp_v:,.2f}</td>
                    </tr>
                  </tbody>
                </table>

                <table class="sig-table" style="width: 100%; border-collapse: collapse; margin-top: 40px; font-family: Arial, sans-serif; font-size: 14pt; page-break-inside: avoid;">
                  <tr>
                    <td style="width: 60%;"></td>
                    <td style="width: 40%; text-align: center;">
                      <strong>مسؤول المستودع</strong><br><br>
                      الاسم: أحمد علي دعلاج<br><br>
                      التوقيع: .............................
                    </td>
                  </tr>
                </table>
              </div>
            </div>
            <style>
              .exp-sum-table th {{
                border: 1px solid #000;
                padding: 3px 2px;
                line-height: 1.15;
                white-space: normal;
                word-wrap: break-word;
                overflow-wrap: break-word;
                vertical-align: middle;
              }}
              .exp-sum-table td {{
                border: 1px solid #000;
                padding: 2px 3px;
                line-height: 1.15;
                word-wrap: break-word;
              }}
              .sig-table td {{ border: none !important; padding: 4px; }}
              .print-page {{ padding-top: 40mm; }}
              @page {{ size: A4 portrait; margin: 40mm 10mm 10mm 10mm; }}
              @media print {{
                .no-print {{ display: none !important; }}
                body {{ margin: 0; padding: 0; }}
                .print-page {{ padding-top: 0 !important; }}
              }}
            </style>
            """
            components.html(exp_summary_pdf_html, height=620, scrolling=True)
    
        if sel_year != "الكل" and sel_month_label == "الكل" and not app_rep.empty:
                st.markdown(f"#### 📈 الملخص الشهري لعام {sel_year} (العمليات المعتمدة):")
                monthly_sum = app_rep.groupby("الشهر", as_index=False).agg(
                    عدد_العمليات=("id", "count"),
                    إجمالي_الكراتين=("cartons_out", "sum"),
                    إجمالي_النسخ=("qty_out", "sum"),
                    إجمالي_القيمة_ريال=("total_value", "sum")
                )
                monthly_sum["الشهر"] = monthly_sum["الشهر"].map(months_ar)
                monthly_sum["إجمالي_القيمة_ريال"] = monthly_sum["إجمالي_القيمة_ريال"].round(2)
                st.dataframe(monthly_sum, use_container_width=True, hide_index=True)
    
    status_map = {"pending": "⏳ قيد الانتظار", "approved": "✅ معتمد", "reversed": "↩️ تم التراجع"}
    rep_df["الحالة"] = rep_df["status"].map(status_map).fillna(rep_df["status"])
    clean_rep = rep_df.drop(columns=["status", "dt_التاريخ", "الشهر", "السنة"], errors="ignore")

    with st.expander("📄 سجل العمليات التفصيلي (اضغط للعرض)", expanded=False):
        st.dataframe(clean_rep, use_container_width=True, hide_index=True)   

    buf_t = io.BytesIO()
    with pd.ExcelWriter(buf_t, engine='openpyxl') as w:
        clean_rep.to_excel(w, index=False, sheet_name="التقرير_التفصيلي")
        if sel_year != "الكل" and sel_month_label == "الكل" and not app_rep.empty:
            monthly_sum.to_excel(w, index=False, sheet_name="الملخص_الشهري")
    st.download_button(
        f"📥 تحميل التقرير إكسل ({sel_lang} - {sel_year} - {sel_month_label})",
        buf_t.getvalue(),
        f"تقرير_المنصرفات_{sel_lang}_{sel_year}_{sel_month_label}.xlsx"
    )
else:
      st.info("لا توجد عمليات صرف مسجلة.")
      
if role in ("user", "admin"):
    if "طلب أمر صرف" in st.session_state.active_tab:
        st.subheader("📋 إنشاء أمر صرف موحد (يدعم أكثر من كتاب)")
        if "order_cart" not in st.session_state:
            st.session_state.order_cart = []
        if not df_books.empty:
            col_b, col_q, col_btn = st.columns([4, 2, 2])
            with col_b:
                s_disp = st.selectbox("اختر الكتاب", df_books["label"].tolist(), key="d_sel")
                b_row = df_books[df_books["label"] == s_disp].iloc[0]
            with col_q:
                max_c = max(1, int(b_row["عدد الكراتين"]))
                c_out = st.number_input(
                    f"الكراتين (المتوفر: {b_row['عدد الكراتين']})",
                    min_value=1,
                    max_value=max_c,
                    step=1
                )
            with col_btn:
                st.write("")
                st.write("")
                if st.button("➕ إضافة للأمر", use_container_width=True):
                    if int(b_row["عدد الكراتين"]) < int(c_out):
                        st.error("الكمية أكبر من المتوفر!")
                    else:
                        b_code = int(b_row["الكود"])
                        exists = False
                        for item in st.session_state.order_cart:
                            if item["book_code"] == b_code:
                                item["cartons_out"] = int(c_out)
                                item["qty_out"] = int(c_out) * int(b_row["الكمية داخل الكرتون"])
                                item["total_value"] = round(item["qty_out"] * float(b_row["سعر الكتاب"]), 2)
                                st.session_state[f"cart_qty_{b_code}"] = int(c_out)
                                exists = True
                                break
                        if not exists:
                            q_o = int(c_out) * int(b_row["الكمية داخل الكرتون"])
                            v_o = round(q_o * float(b_row["سعر الكتاب"]), 2)
                            st.session_state.order_cart.append({
                                "book_code": b_code,
                                "book_name": b_row["اسم الكتاب"],
                                "language": b_row["اللغة"],
                                "cartons_out": int(c_out),
                                "qty_out": q_o,
                                "total_value": v_o
                            })
                        st.rerun()

            # عرض الكتب المضافة مع إمكانية تعديل الكمية (+/-) أو الحذف لكل كتاب
            if st.session_state.order_cart:
                st.markdown("#### الكتب المضافة في هذا الأمر:")
                
                # ترويسة الجدول التفاعلي
                h1, h2, h3, h4, h5, h6, h7 = st.columns([0.8, 2.6, 1.0, 1.8, 1.1, 1.2, 0.7])
                h1.markdown("**الكود**")
                h2.markdown("**اسم الكتاب**")
                h3.markdown("**اللغة**")
                h4.markdown("**عدد الكراتين**")
                h5.markdown("**إجمالي النسخ**")
                h6.markdown("**القيمة (ريال)**")
                h7.markdown("**حذف**")
                st.markdown("<hr style='margin: 4px 0 8px 0;'>", unsafe_allow_html=True)

                item_to_delete = None

                for idx, item in enumerate(st.session_state.order_cart):
                    code = item["book_code"]
                    bk_info = df_books[df_books["الكود"] == code]
                    if not bk_info.empty:
                        avail_c = max(1, int(bk_info.iloc[0]["عدد الكراتين"]))
                        pack_sz = int(bk_info.iloc[0]["الكمية داخل الكرتون"])
                        unit_pr = float(bk_info.iloc[0]["سعر الكتاب"])
                    else:
                        avail_c = max(1, int(item["cartons_out"]))
                        pack_sz = int(item["qty_out"] // item["cartons_out"]) if item["cartons_out"] > 0 else 1
                        unit_pr = float(item["total_value"] / item["qty_out"]) if item["qty_out"] > 0 else 0.0

                    c1, c2, c3, c4, c5, c6, c7 = st.columns([0.8, 2.6, 1.0, 1.8, 1.1, 1.2, 0.7])
                    c1.write(f"{code}")
                    c2.write(f"**{item['book_name']}**")
                    c3.write(f"{item['language']}")

                    with c4:
                        qty_key = f"cart_qty_{code}"
                        new_c = st.number_input(
                            "الكراتين",
                            min_value=1,
                            max_value=avail_c,
                            value=min(int(item["cartons_out"]), avail_c),
                            step=1,
                            key=qty_key,
                            label_visibility="collapsed"
                        )
                        if int(new_c) != int(item["cartons_out"]):
                            st.session_state.order_cart[idx]["cartons_out"] = int(new_c)
                            st.session_state.order_cart[idx]["qty_out"] = int(new_c) * pack_sz
                            st.session_state.order_cart[idx]["total_value"] = round(
                                st.session_state.order_cart[idx]["qty_out"] * unit_pr, 2
                            )
                            st.rerun()

                    c5.write(f"{item['qty_out']:,}")
                    c6.write(f"{item['total_value']:,.2f}")

                    with c7:
                        if st.button("🗑️", key=f"del_cart_{code}", help="حذف هذا الكتاب من القائمة", use_container_width=True):
                            item_to_delete = idx

                if item_to_delete is not None:
                    removed_code = st.session_state.order_cart[item_to_delete]["book_code"]
                    st.session_state.order_cart.pop(item_to_delete)
                    st.session_state.pop(f"cart_qty_{removed_code}", None)
                    st.rerun()

                # سطر الإجمالي الكلي للأمر
                tot_c_cart = sum(x["cartons_out"] for x in st.session_state.order_cart)
                tot_q_cart = sum(x["qty_out"] for x in st.session_state.order_cart)
                tot_v_cart = sum(x["total_value"] for x in st.session_state.order_cart)
                st.info(
                    f"**إجمالي الأمر الحالي:** {len(st.session_state.order_cart)} أصناف | "
                    f"**{tot_c_cart:,}** كرتون | **{tot_q_cart:,}** نسخة | **{tot_v_cart:,.2f}** ريال"
                )

                if st.button("🗑️ إفراغ القائمة بالكامل"):
                    for x in st.session_state.order_cart:
                        st.session_state.pop(f"cart_qty_{x['book_code']}", None)
                    st.session_state.order_cart = []
                    st.rerun()

                with st.form("submit_multi_order"):
                    rec = st.text_input("الجهة المستلمة / اسم المستفيد:")
                    if st.form_submit_button("إرسال أمر الصرف الموحد للموافقة", type="primary"):
                        if not rec.strip():
                            st.error("يرجى كتابة اسم الجهة المستلمة!")
                        else:
                            import time
                            oid = f"ORD-{int(time.time()) % 1000000}"
                            payloads = []
                            for item in st.session_state.order_cart:
                                payloads.append({
                                    "order_id": oid,
                                    "book_code": item["book_code"],
                                    "book_name": item["book_name"],
                                    "language": item["language"],
                                    "cartons_out": item["cartons_out"],
                                    "qty_out": item["qty_out"],
                                    "total_value": item["total_value"],
                                    "recipient": rec.strip(),
                                    "status": "pending",
                                    "requested_by": user["username"]
                                })
                            with st.spinner("جاري إرسال الطلب..."):
                                res_p = requests.post(
                                    f"{SUPABASE_URL}/rest/v1/transactions",
                                    json=payloads,
                                    headers=HEADERS
                                )
                            if res_p.ok:
                                for x in st.session_state.order_cart:
                                    st.session_state.pop(f"cart_qty_{x['book_code']}", None)
                                st.session_state.order_cart = []
                                log_audit(user["username"], "إنشاء أمر صرف", f"طلب أمر صرف {oid} للجهة {rec.strip()}")
                                clear_cache()
                                st.success(f"تم إرسال أمر الصرف الموحد ({oid}) بنجاح وهو بانتظار الطباعة والاعتماد من الأدمن")
                                st.rerun()
                            else:
                                st.error(f"حدث خطأ أثناء الإرسال: {res_p.text}")
if role in ("user", "admin") and st.session_state.active_tab == "📥 توريد كميات":
    st.subheader("📥 توريد وإضافة كراتين لكتاب موجود")
    if not df_books.empty:
        s_add = st.selectbox("اختر الكتاب للتوريد:", df_books["label"].tolist(), key="a_sel")
        a_row = df_books[df_books["label"] == s_add].iloc[0]
        st.info(f"الرصيد الحالي: **{a_row['عدد الكراتين']} كرتون** | السعة: **{a_row['الكمية داخل الكرتون']} نسخة/كرتون**")
        with st.form("f_add_stk"):
            c_in = st.number_input("عدد الكراتين الموردة (المضافة):", min_value=1, value=1, step=1)
            sup_notes = st.text_input("ملاحظات / مصدر التوريد (اختياري):")
            if st.form_submit_button("➕ إضافة للمخزون وتسجيل العملية"):
                new_cartons = int(a_row["عدد الكراتين"]) + int(c_in)
                qty_added = int(c_in) * int(a_row["الكمية داخل الكرتون"])
                r_upd = requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(a_row['الكود'])}"}, json={"عدد الكراتين": new_cartons}, headers=HEADERS)
                if r_upd.ok:
                    requests.post(f"{SUPABASE_URL}/rest/v1/supplies", json={
                        "book_code": int(a_row["الكود"]),
                        "book_name": a_row["اسم الكتاب"],
                        "language": a_row["اللغة"],
                        "cartons_in": int(c_in),
                        "qty_in": qty_added,
                        "added_by": user["username"],
                        "notes": sup_notes.strip()
                    }, headers=HEADERS)
                    st.success(f"تمت إضافة {c_in} كرتون ({qty_added} نسخة) وتسجيلها في سجل التوريدات!")
                    log_audit(user["username"], "توريد كميات", f"إضافة {c_in} كرتون لكتاب: {a_row['اسم الكتاب']}")
                    clear_cache()
                    st.rerun()

    st.divider()
    st.subheader("📜 سجل عمليات التوريد السابقة")
    df_sup = get_data("supplies", "created_at.desc")
    if not df_sup.empty:
        st.dataframe(df_sup, use_container_width=True, hide_index=True)
    else:
        st.info("لا توجد عمليات توريد مسجلة في السجل بعد.")

if role in ("user", "admin") and st.session_state.active_tab == "➕ إضافة كتاب / استيراد":
    nxt_c = int(df_books["الكود"].max()) + 1 if not df_books.empty else 1
    st.info(f"الكود التلقائي للكتاب الجديد: **{nxt_c}**")
    types = sorted(df_books["نوع الصنف"].dropna().unique().tolist()) if not df_books.empty else []
    topics = sorted(df_books["الموضوع"].dropna().unique().tolist()) if not df_books.empty else []
    lgs = sorted(df_books["اللغة"].dropna().unique().tolist()) if not df_books.empty else []
    with st.form("f_new_bk"):
        bn = st.text_input("اسم الكتاب:")
        col1, col2, col3 = st.columns(3)
        with col1:
            st_t = st.selectbox("نوع الصنف:", ["+ جديد"] + types)
            nt_t = st.text_input("صنف جديد:")
        with col2:
            st_tp = st.selectbox("الموضوع:", ["+ جديد"] + topics)
            nt_tp = st.text_input("موضوع جديد:")
        with col3:
            st_l = st.selectbox("اللغة:", ["+ جديد"] + lgs)
            nt_l = st.text_input("لغة جديدة:")
        col4, col5, col6 = st.columns(3)
        with col4: bc_cnt = st.number_input("عدد الكراتين:", min_value=0, value=0, step=1)
        with col5: bq_in = st.number_input("الكمية داخل الكرتون:", min_value=1, value=1, step=1)
        with col6: bp_val = st.number_input("سعر الكتاب:", min_value=0.0, value=0.0, step=0.10, format="%.2f")
        if st.form_submit_button("💾 حفظ الكتاب وتوليد الباركود"):
            if bn.strip():
                pay = {"الكود": nxt_c, "اسم الكتاب": bn.strip(), "نوع الصنف": nt_t.strip() if st_t == "+ جديد" else st_t, "الموضوع": nt_tp.strip() if st_tp == "+ جديد" else st_tp, "اللغة": nt_l.strip() if st_l == "+ جديد" else st_l, "عدد الكراتين": int(bc_cnt), "الكمية داخل الكرتون": int(bq_in), "سعر الكتاب": float(bp_val)}
                if requests.post(f"{SUPABASE_URL}/rest/v1/books", json=pay, headers=HEADERS).ok:
                    st.success(f"تم الحفظ بالكود {nxt_c}!")
                    st.rerun()
            else: st.error("أدخل اسم الكتاب!")

    st.divider()
    up_xl = st.file_uploader("📤 استيراد جماعي من إكسل (.xlsx):", type=["xlsx"])
    if up_xl:
        df_x = pd.read_excel(up_xl)
        st.dataframe(df_x.head(), use_container_width=True)
        if st.button("🚀 تنفيذ الاستيراد الجماعي", key="bulk_btn"):
            with st.spinner("جاري استيراد الكتب، يرجى الانتظار..."):
                sc = int(df_books["الكود"].max()) + 1 if not df_books.empty else 1
                recs = [{"الكود": sc + i, "اسم الكتاب": str(r.get("اسم الكتاب", "")), "نوع الصنف": str(r.get("نوع الصنف", "")), "الموضوع": str(r.get("الموضوع", "")), "اللغة": str(r.get("اللغة", "")), "عدد الكراتين": int(r.get("عدد الكراتين", 0)), "الكمية داخل الكرتون": int(r.get("الكمية داخل الكرتون", 1)), "سعر الكتاب": float(r.get("سعر الكتاب", 0.0))} for i, r in df_x.iterrows()]
                if requests.post(f"{SUPABASE_URL}/rest/v1/books", json=recs, headers=HEADERS).ok:
                    log_audit(user["username"], "استيراد جماعي", f"استيراد {len(recs)} كتاب من ملف إكسل")
                    clear_cache()
                    st.success(f"تم استيراد {len(recs)} كتاب بنجاح!")
                    st.rerun()

if role == "admin" and st.session_state.active_tab == "✅ اعتماد / تراجع الصرف":
    st.subheader("⏳ أوامر صرف بانتظار التسليم والاعتماد")
    pending_df = df_trans[df_trans["status"] == "pending"].copy() if not df_trans.empty else pd.DataFrame()
    
    if not pending_df.empty:
        # توحيد رقم الأمر للطلبات القديمة أو الجديدة
        pending_df["order_id"] = pending_df["order_id"].replace("", pd.NA)
        pending_df["grp_id"] = pending_df["order_id"].fillna("REQ-" + pending_df["id"].astype(str))
        
        for oid, group in pending_df.groupby("grp_id", sort=False):
            first = group.iloc[0]
            date_str = str(first.get("created_at", ""))[:10]
            tot_cartons = int(group["cartons_out"].sum())
            tot_copies = int(group["qty_out"].sum())
            
            with st.container(border=True):
                st.write(f"**رقم الأمر:** `{oid}` | **الجهة المستلمة:** {first['recipient']} | **عدد الأصناف:** {len(group)} | **إجمالي الكراتين:** {tot_cartons} | **بواسطة:** {first.get('requested_by', '')}")
                
                # بناء صفوف الجدول لبطاقة الطباعة
                    # بناء صفوف الجدول لبطاقة الطباعة مع إظهار سعة الكرتون
                rows_html = ""
                for idx_r, (_, r_item) in enumerate(group.iterrows(), 1):
                    c_cnt = int(r_item['cartons_out'])
                    q_tot = int(r_item['qty_out'])
                    per_carton = int(q_tot // c_cnt) if c_cnt > 0 else 0
                    rows_html += f"""
                    <tr>
                        <td style="padding: 7px;">{idx_r}</td>
                        <td style="padding: 7px;">{r_item['book_code']}</td>
                        <td style="padding: 7px; text-align: right;">{r_item['book_name']}</td>
                        <td style="padding: 7px;">{r_item.get('language', '')}</td>
                        <td style="padding: 7px;"><b>{c_cnt}</b></td>
                        <td style="padding: 7px;">{per_carton}</td>
                        <td style="padding: 7px;"><b>{q_tot}</b></td>
                    </tr>
                    """

                with st.expander(f"🖨️ معاينة وطباعة بطاقة أمر الصرف الموحدة ({oid})"):
                    receipt_html = f"""
                    <div dir="rtl" style="font-family: Tahoma, Arial, sans-serif; border: 2px solid #333; padding: 20px; border-radius: 8px; background: #fff; color: #000;">
                        <div style="text-align: center; border-bottom: 2px solid #333; padding-bottom: 10px; margin-bottom: 15px;">
                            <h2 style="margin: 0;">📚 أمر صرف مستودعي</h2>
                            <p style="margin: 5px 0 0 0; font-size: 14px;">رقم الأمر: <b>{oid}</b> &nbsp;|&nbsp; التاريخ: <b>{date_str}</b></p>
                        </div>
                        <table style="width: 100%; border-collapse: collapse; margin-bottom: 15px; font-size: 14px;">
                            <tr>
                                <td style="padding: 6px;"><b>الجهة المستلمة:</b> {first['recipient']}</td>
                                <td style="padding: 6px;"><b>مقدم الطلب:</b> {first.get('requested_by', '')}</td>
                            </tr>
                        </table>
                        <table style="width: 100%; border-collapse: collapse; text-align: center; font-size: 13px;" border="1">
                            <thead style="background-color: #f0f2f6;">
                                <tr>
                                    <th style="padding: 8px;">م</th>
                                    <th style="padding: 8px;">كود الكتاب</th>
                                    <th style="padding: 8px;">اسم الكتاب</th>
                                    <th style="padding: 8px;">اللغة</th>
                                    <th style="padding: 8px;">عدد الكراتين</th>
                                    <th style="padding: 8px;">النسخ بالكرتون</th>
                                    <th style="padding: 8px;">إجمالي النسخ</th>
                                </tr>
                            </thead>
                            <tbody>
                                {rows_html}
                                <tr style="background-color: #f8f9fa; font-weight: bold;">
                                    <td colspan="4" style="padding: 8px;">الإجمالي الكلي للأمر</td>
                                    <td style="padding: 8px;">{tot_cartons} كرتون</td>
                                    <td style="padding: 8px;">-</td>
                                    <td style="padding: 8px;">{tot_copies} نسخة</td>
                                </tr>
                            </tbody>
                        </table>
                        <div style="display: flex; justify-content: space-between; margin-top: 35px; text-align: center; font-size: 13px;">
                            <div><b>توقيع أمين المستودع</b><br><br>.........................</div>
                            <div><b>توقيع المستلم</b><br><br>.........................</div>
                            <div><b>اعتماد الإدارة</b><br><br>.........................</div>
                        </div>
                        <div class="no-print" style="text-align: center; margin-top: 20px;">
                            <button onclick="window.print()" style="background: #1f77b4; color: white; border: none; padding: 10px 25px; font-size: 15px; border-radius: 6px; cursor: pointer;">🖨️ طباعة البطاقة الآن</button>
                        </div>
                    </div>
                    <style>@media print {{ .no-print {{ display: none !important; }} }}</style>
                    """

                    # ضبط ارتفاع الإطار تلقائياً حسب عدد الكتب في الأمر
                    calc_height = 350 + (len(group) * 35)
                    components.html(receipt_html, height=calc_height, scrolling=True)

                b_ok, b_rej = st.columns(2)
                with b_ok:
                    if st.button(f"✅ موافقة واعتماد الأمر بالكامل بعد التسليم ({oid})", key=f"app_{oid}"):
                        # التحقق أولاً من توفر الرصيد لجميع الكتب في الأمر
                        all_available = True
                        for _, item_chk in group.iterrows():
                            cur_bk = df_books[df_books["الكود"] == item_chk["book_code"]]
                            if cur_bk.empty or int(cur_bk.iloc[0]["عدد الكراتين"]) < int(item_chk["cartons_out"]):
                                all_available = False
                                st.error(f"الرصيد غير كافٍ للكتاب: {item_chk['book_name']}")
                                break
                        
                        if all_available:
                            for _, item_exec in group.iterrows():
                                cur_bk = df_books[df_books["الكود"] == item_exec["book_code"]]
                                new_qty = int(cur_bk.iloc[0]["عدد الكراتين"]) - int(item_exec["cartons_out"])
                                requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(item_exec['book_code'])}"}, json={"عدد الكراتين": new_qty}, headers=HEADERS)
                                requests.patch(f"{SUPABASE_URL}/rest/v1/transactions", params={"id": f"eq.{int(item_exec['id'])}"}, json={"status": "approved"}, headers=HEADERS)
                            st.success(f"تم اعتماد الأمر ({oid}) وخصم جميع الكتب من المستودع بنجاح!")
                            st.rerun()

                with b_rej:
                    if st.button(f"❌ رفض وإلغاء الأمر بالكامل ({oid})", key=f"rej_{oid}"):
                        for _, item_del in group.iterrows():
                            requests.delete(f"{SUPABASE_URL}/rest/v1/transactions", params={"id": f"eq.{int(item_del['id'])}"}, headers=HEADERS)
                        st.warning(f"تم رفض وحذف الأمر ({oid}).")
                        st.rerun()
    else:
        st.info("لا توجد أوامر صرف معلقة حالياً.")

    st.divider()
    st.subheader("↩️ التراجع عن أمر صرف معتمد (إعادة جميع الكميات للمستودع)")
    app_df = df_trans[df_trans["status"] == "approved"].copy() if not df_trans.empty else pd.DataFrame()
    if not app_df.empty:
        app_df["grp_id"] = app_df["order_id"].fillna("REQ-" + app_df["id"].astype(str))
        order_options = []
        for oid, grp in app_df.groupby("grp_id", sort=False):
            f_row = grp.iloc[0]
            order_options.append(f"{oid} | المستلم: {f_row['recipient']} | الأصناف: {len(grp)} | إجمالي الكراتين: {int(grp['cartons_out'].sum())}")
        
        sel_rev = st.selectbox("اختر الأمر المعتمد للتراجع عنه بالكامل:", order_options)
        target_oid = sel_rev.split(" | ")[0]
        target_group = app_df[app_df["grp_id"] == target_oid]
        
        if st.button("↩️ تأكيد التراجع وإرجاع جميع كتب الأمر للمستودع"):
            for _, rev_item in target_group.iterrows():
                cur_bk = df_books[df_books["الكود"] == rev_item["book_code"]]
                if not cur_bk.empty:
                    restored_qty = int(cur_bk.iloc[0]["عدد الكراتين"]) + int(rev_item["cartons_out"])
                    requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(rev_item['book_code'])}"}, json={"عدد الكراتين": restored_qty}, headers=HEADERS)
                requests.patch(f"{SUPABASE_URL}/rest/v1/transactions", params={"id": f"eq.{int(rev_item['id'])}"}, json={"status": "reversed"}, headers=HEADERS)
            st.success(f"تم التراجع عن الأمر ({target_oid}) وإعادة جميع الكميات إلى رصيد المستودع بنجاح!")
            st.rerun()
    else:
        st.write("لا توجد أوامر صرف معتمدة للتراجع عنها.")

if role == "admin" and st.session_state.active_tab == "✏️ تعديل / حذف الكتب":
    st.subheader("✏️ تعديل بيانات كتاب أو حذفه (للأدمن فقط)")
    if not df_books.empty:
        s_ed = st.selectbox(
            "اختر الكتاب للتعديل أو الحذف:",
            df_books["label"].tolist(),
            index=None,
            placeholder="ابحث بالاسم أو الكود واختر الكتاب...",
            key="e_sel"
        )
        if s_ed:
            er = df_books[df_books["label"] == s_ed].iloc[0]
            with st.form("f_ed_bk"):
                en = st.text_input("اسم الكتاب:", value=str(er["اسم الكتاب"]))
                et = st.text_input("نوع الصنف:", value=str(er["نوع الصنف"]))
                etp = st.text_input("الموضوع:", value=str(er["الموضوع"]))
                el = st.text_input("اللغة:", value=str(er["اللغة"]))
                ec = st.number_input("عدد الكراتين:", value=int(er["عدد الكراتين"]), step=1)
                eq = st.number_input("الكمية داخل الكرتون:", value=int(er["الكمية داخل الكرتون"]), step=1)
                ep = st.number_input("سعر الكتاب:", value=float(er["سعر الكتاب"]), step=0.10, format="%.2f")
                if st.form_submit_button("💾 حفظ التعديلات", type="primary"):
                    requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(er['الكود'])}"}, json={"اسم الكتاب": en.strip(), "نوع الصنف": et.strip(), "الموضوع": etp.strip(), "اللغة": el.strip(), "عدد الكراتين": int(ec), "الكمية داخل الكرتون": int(eq), "سعر الكتاب": float(ep)}, headers=HEADERS)
                    log_audit(user["username"], "تعديل كتاب", f"تعديل بيانات كتاب ({en.strip()}) كود {er['الكود']}")
                    clear_cache()
                    st.success("تم التعديل بنجاح!")
                    st.rerun()

            st.divider()
            with st.expander("⚠️ منطقة الخطر: حذف الكتاب نهائياً"):
                st.warning(f"أنت على وشك حذف كتاب: **{er['اسم الكتاب']}** (كود: {er['الكود']}) نهائياً من قاعدة البيانات!")
                confirm_del_bk = st.checkbox("نعم، أؤكد رغبتي في حذف هذا الكتاب نهائياً ولا يمكن التراجع عن ذلك.", key="chk_del_bk")
                if st.button("🗑️ تنفيذ الحذف النهائي للكتاب", disabled=not confirm_del_bk):
                    requests.delete(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(er['الكود'])}"}, headers=HEADERS)
                    st.session_state["e_sel"] = None
                    st.session_state["chk_del_bk"] = False
                    log_audit(user["username"], "حذف كتاب نهائياً", f"حذف كتاب ({er['اسم الكتاب']}) كود {er['الكود']}")
                    clear_cache()
                    st.success("تم حذف الكتاب نهائياً!")
                    st.rerun()

if role == "admin" and st.session_state.active_tab == "👥 إدارة المستخدمين":
    st.subheader("💾 النسخة الاحتياطية الشاملة للنظام")
    st.caption("تحميل ملف إكسل واحد يحتوي على 4 أوراق: (الجرد الكامل، سجل المنصرفات، سجل التوريدات، وقائمة المستخدمين).")
    if st.button("📦 تجهيز النسخة الاحتياطية الشاملة الآن"):
        df_sup_bk = get_data("supplies", "created_at.desc")
        df_usr_bk = get_data("users")
        bk_buf = io.BytesIO()
        with pd.ExcelWriter(bk_buf, engine='openpyxl') as writer:
            if not df_books.empty:
                df_books.drop(columns=["label"], errors="ignore").to_excel(writer, index=False, sheet_name="الجرد_الكامل")
            if not df_trans.empty:
                df_trans.to_excel(writer, index=False, sheet_name="سجل_المنصرفات")
            if not df_sup_bk.empty:
                df_sup_bk.to_excel(writer, index=False, sheet_name="سجل_التوريدات")
            if not df_usr_bk.empty:
                df_usr_bk[["id", "username", "role", "created_at"]].to_excel(writer, index=False, sheet_name="المستخدمين")
        st.download_button(
            label="⬇️ اضغط هنا لتحميل ملف النسخة الاحتياطية (.xlsx)",
            data=bk_buf.getvalue(),
            file_name=f"نسخة_احتياطية_مستودع_الكتب_{pd.Timestamp.now().strftime('%Y-%m-%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary"
        )

    st.divider()
    st.subheader("➕ إضافة مستخدم جديد")
    with st.form("f_add_usr"):
        nu = st.text_input("اسم المستخدم الجديد:")
        np = st.text_input("كلمة المرور:")
        nr = st.selectbox("الصلاحية:", [("user", "مستخدم"), ("viewer", "مشاهد"), ("admin", "أدمن")], format_func=lambda x: x[1])
        if st.form_submit_button("➕ إنشاء الحساب"):
            if nu.strip() and np.strip():
                if requests.post(f"{SUPABASE_URL}/rest/v1/users", json={"username": nu.strip(), "password": np.strip(), "role": nr[0]}, headers=HEADERS).ok:
                    st.success("تم الإنشاء! انسخ الرسالة وأرسلها للمستخدم:")
                    st.code(f"رابط الدخول: {APP_URL}\nاسم المستخدم: {nu.strip()}\nكلمة المرور: {np.strip()}\nالصلاحية: {nr[1]}", language="text")
                else: st.error("اسم المستخدم موجود مسبقاً!")

    st.divider()
    st.subheader("👥 قائمة المستخدمين وحذف الحسابات")
    df_au = get_data("users")
    if not df_au.empty:
        st.dataframe(df_au[["id", "username", "role"]], use_container_width=True, hide_index=True)
        others = [x for x in df_au["username"].tolist() if x != "admin"]
        if others:
            du = st.selectbox("اختر مستخدماً لحذفه:", others)
            confirm_del_usr = st.checkbox(f"تأكيد حذف حساب المستخدم ({du}) نهائياً", key="chk_del_usr")
            if st.button("🗑️ حذف المستخدم", disabled=not confirm_del_usr):
                requests.delete(f"{SUPABASE_URL}/rest/v1/users", params={"username": f"eq.{du}"}, headers=HEADERS)
                log_audit(user["username"], "حذف مستخدم", f"حذف حساب المستخدم: {du}")
                clear_cache()
                st.success(f"تم حذف المستخدم {du}!")
                st.rerun()
    st.divider()
    st.subheader("🛡️ سجل الرقابة ومتابعة العمليات (Audit Log)")
    df_audit = get_data("audit_logs", "created_at.desc")
    if not df_audit.empty:
        df_audit_disp = df_audit.rename(columns={
            "id": "م", "created_at": "التاريخ والوقت", "username": "المستخدم",
            "action": "نوع العملية", "details": "التفاصيل"
    })
        df_audit_disp["التاريخ والوقت"] = df_audit_disp["التاريخ والوقت"].astype(str).str[:19].str.replace("T", " ")
        st.dataframe(df_audit_disp, use_container_width=True, hide_index=True)
    else:
        st.info("لا توجد عمليات مسجلة في سجل الرقابة بعد.")
