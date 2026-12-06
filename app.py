import streamlit as st
import pandas as pd
import requests
import io
import barcode
from barcode.writer import ImageWriter

st.set_page_config(page_title="مستودع الكتب", page_icon="📚", layout="wide")

PROJECT_ID = "duwtjjmvznujvmerbpnw"
SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
SUPABASE_KEY = st.secrets["SUPABASE_KEY"].strip()
APP_URL = "https://streamlit.app"
HEADERS = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json", "Prefer": "return=representation"}

def get_data(table, order=None):
    params = {"select": "*"}
    if order: params["order"] = order
    r = requests.get(f"{SUPABASE_URL}/rest/v1/{table}", params=params, headers=HEADERS)
    if not r.ok:
        st.error(f"خطأ من قاعدة البيانات ({table}): {r.status_code} - {r.text}")
        return pd.DataFrame()
    return pd.DataFrame(r.json())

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
                m = df_u[(df_u["username"].astype(str) == u.strip()) & (df_u["password"].astype(str) == p.strip())]
                if not m.empty:
                    st.session_state.user = m.iloc[0].to_dict()
                    st.rerun()
            st.error("بيانات الدخول غير صحيحة!")
    st.stop()

user = st.session_state.user
role = user["role"]
roles_ar = {"admin": "أدمن", "user": "مستخدم", "viewer": "مشاهد"}

with st.sidebar:
    st.success(f"مرحباً: **{user['username']}** ({roles_ar.get(role, role)})")
    with st.expander("🔑 تغيير كلمة المرور"):
        with st.form("chg_pw"):
            np1 = st.text_input("كلمة المرور الجديدة:", type="password")
            np2 = st.text_input("تأكيد كلمة المرور:", type="password")
            if st.form_submit_button("حفظ"):
                if np1.strip() and np1 == np2:
                    if requests.patch(f"{SUPABASE_URL}/rest/v1/users", params={"username": f"eq.{user['username']}"}, json={"password": np1.strip()}, headers=HEADERS).ok:
                        st.success("تم التغيير بنجاح!")
                else: st.error("كلمتا المرور غير متطابقتين!")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

st.title("📚 نظام إدارة مستودع الكتب")
df_books = get_data("books")
df_trans = get_data("transactions", "created_at.desc")

if not df_books.empty:
    df_books = df_books.sort_values(by="الكود").reset_index(drop=True)
    df_books["إجمالي النسخ"] = df_books["عدد الكراتين"] * df_books["الكمية داخل الكرتون"]
    df_books["القيمة الإجمالية"] = (df_books["إجمالي النسخ"] * df_books["سعر الكتاب"]).round(2)
    df_books["label"] = df_books["الكود"].astype(str) + " - " + df_books["اسم الكتاب"] + " (" + df_books["اللغة"].fillna("") + ")"

langs = ["الكل"] + sorted(df_books["اللغة"].dropna().unique().tolist()) if not df_books.empty else ["الكل"]
sel_lang = st.selectbox("🌐 تصفية وتقرير حسب اللغة:", langs)

v_books = df_books[df_books["اللغة"] == sel_lang].copy() if (sel_lang != "الكل" and not df_books.empty) else df_books.copy()
v_trans = df_trans[df_trans["language"] == sel_lang].copy() if (sel_lang != "الكل" and not df_trans.empty) else df_trans.copy()

c1, c2, c3, c4 = st.columns(4)
c1.metric("إجمالي الكراتين", f"{int(v_books['عدد الكراتين'].sum()):,}" if not v_books.empty else "0")
c2.metric("إجمالي النسخ", f"{int(v_books['إجمالي النسخ'].sum()):,}" if not v_books.empty else "0")
c3.metric("قيمة المخزون (ريال)", f"{float(v_books['القيمة الإجمالية'].sum()):,.2f}" if not v_books.empty else "0.00")
c4.metric("قيمة المنصرف مجاناً", f"{float(v_trans['total_value'].sum()):,.2f}" if not v_trans.empty else "0.00")
st.divider()

t_names = ["📦 الجرد والباركود", "📋 سجل المنصرفات"]
if role in ("user", "admin"): t_names += ["📤 تسجيل صرف", "📥 توريد كميات", "➕ إضافة كتاب / استيراد"]
if role == "admin": t_names += ["✏️ تعديل / حذف الكتب", "👥 إدارة المستخدمين"]
tabs = st.tabs(t_names)

with tabs[0]:
    st.caption("💡 للبحث الفوري دون ضغط Enter: مرر الفأرة فوق الجدول واضغط أيقونة العدسة 🔍 في أعلى يمين الجدول.")
    search = st.text_input("🔍 أو اكتب هنا واضغط Enter للبحث في كامل الجدول:", key="s_live")
    f_df = v_books.drop(columns=["label"], errors="ignore").copy()
    if search and not f_df.empty:
        f_df = f_df[f_df.astype(str).apply(lambda x: x.str.contains(search, case=False, na=False)).any(axis=1)]
    st.dataframe(f_df, use_container_width=True, hide_index=True)
    if not f_df.empty:
        col_a, col_b = st.columns([1, 2])
        with col_a:
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine='openpyxl') as w: f_df.to_excel(w, index=False)
            st.download_button(f"📥 تحميل تقرير ({sel_lang})", buf.getvalue(), f"تقرير_{sel_lang}.xlsx")
        with col_b:
            with st.expander("🏷️ عرض وطباعة الباركود"):
                sel_bc = st.selectbox("اختر الكتاب:", (f_df["الكود"].astype(str) + " - " + f_df["اسم الكتاب"]).tolist())
                code_bc = sel_bc.split(" - ")[0]
                img_bc = get_barcode(code_bc)
                st.image(img_bc, width=220)
                st.download_button("⬇️ تحميل الباركود", img_bc, f"barcode_{code_bc}.png", "image/png")

with tabs[1]:
    st.dataframe(v_trans, use_container_width=True, hide_index=True)
    if not v_trans.empty:
        buf_t = io.BytesIO()
        with pd.ExcelWriter(buf_t, engine='openpyxl') as w: v_trans.to_excel(w, index=False)
        st.download_button("📥 تحميل سجل المنصرفات", buf_t.getvalue(), f"منصرفات_{sel_lang}.xlsx")

if role in ("user", "admin"):
    with tabs[2]:
        if not df_books.empty:
            s_disp = st.selectbox("اختر الكتاب للصرف:", df_books["label"].tolist(), key="d_sel")
            b_row = df_books[df_books["label"] == s_disp].iloc[0]
            st.info(f"المتوفر: **{b_row['عدد الكراتين']} كرتون** | السعة: **{b_row['الكمية داخل الكرتون']}** | السعر: **{b_row['سعر الكتاب']}**")
            with st.form("f_disp"):
                c_out = st.number_input("عدد الكراتين المنصرفة:", min_value=1, max_value=max(1, int(b_row["عدد الكراتين"])), step=1)
                rec = st.text_input("الجهة المستلمة:")
                if st.form_submit_button("✅ تأكيد الصرف"):
                    if b_row["عدد الكراتين"] >= c_out:
                        q_o = int(c_out) * int(b_row["الكمية داخل الكرتون"])
                        v_o = round(q_o * float(b_row["سعر الكتاب"]), 2)
                        requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(b_row['الكود'])}"}, json={"عدد الكراتين": int(b_row["عدد الكراتين"]) - int(c_out)}, headers=HEADERS)
                        requests.post(f"{SUPABASE_URL}/rest/v1/transactions", json={"book_code": int(b_row["الكود"]), "book_name": b_row["اسم الكتاب"], "language": b_row["اللغة"], "cartons_out": int(c_out), "qty_out": q_o, "total_value": v_o, "recipient": rec}, headers=HEADERS)
                        st.success("تم الصرف بنجاح!")
                        st.rerun()

    with tabs[3]:
        if not df_books.empty:
            s_add = st.selectbox("اختر الكتاب للتوريد:", df_books["label"].tolist(), key="a_sel")
            a_row = df_books[df_books["label"] == s_add].iloc[0]
            st.info(f"الرصيد الحالي: **{a_row['عدد الكراتين']} كرتون**")
            with st.form("f_add_stk"):
                c_in = st.number_input("عدد الكراتين الموردة (المضافة):", min_value=1, value=1, step=1)
                if st.form_submit_button("➕ إضافة للمخزون"):
                    requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(a_row['الكود'])}"}, json={"عدد الكراتين": int(a_row["عدد الكراتين"]) + int(c_in)}, headers=HEADERS)
                    st.success("تمت إضافة الكراتين بنجاح!")
                    st.rerun()

    with tabs[4]:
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
            if st.button("🚀 تنفيذ الاستيراد الجماعي"):
                sc = int(df_books["الكود"].max()) + 1 if not df_books.empty else 1
                recs = [{"الكود": sc + i, "اسم الكتاب": str(r.get("اسم الكتاب", "")), "نوع الصنف": str(r.get("نوع الصنف", "")), "الموضوع": str(r.get("الموضوع", "")), "اللغة": str(r.get("اللغة", "")), "عدد الكراتين": int(r.get("عدد الكراتين", 0)), "الكمية داخل الكرتون": int(r.get("الكمية داخل الكرتون", 1)), "سعر الكتاب": float(r.get("سعر الكتاب", 0.0))} for i, r in df_x.iterrows()]
                if requests.post(f"{SUPABASE_URL}/rest/v1/books", json=recs, headers=HEADERS).ok:
                    st.success(f"تم استيراد {len(recs)} كتاب بنجاح!")
                    st.rerun()

if role == "admin":
    with tabs[5]:
        if not df_books.empty:
            s_ed = st.selectbox("اختر الكتاب للتعديل أو الحذف:", df_books["label"].tolist(), key="e_sel")
            er = df_books[df_books["label"] == s_ed].iloc[0]
            with st.form("f_ed_bk"):
                en = st.text_input("اسم الكتاب:", value=str(er["اسم الكتاب"]))
                et = st.text_input("نوع الصنف:", value=str(er["نوع الصنف"]))
                etp = st.text_input("الموضوع:", value=str(er["الموضوع"]))
                el = st.text_input("اللغة:", value=str(er["اللغة"]))
                ec = st.number_input("عدد الكراتين:", value=int(er["عدد الكراتين"]), step=1)
                eq = st.number_input("الكمية داخل الكرتون:", value=int(er["الكمية داخل الكرتون"]), step=1)
                ep = st.number_input("سعر الكتاب:", value=float(er["سعر الكتاب"]), step=0.10, format="%.2f")
                b1, b2 = st.columns(2)
                with b1:
                    if st.form_submit_button("💾 حفظ التعديلات"):
                        requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(er['الكود'])}"}, json={"اسم الكتاب": en.strip(), "نوع الصنف": et.strip(), "الموضوع": etp.strip(), "اللغة": el.strip(), "عدد الكراتين": int(ec), "الكمية داخل الكرتون": int(eq), "سعر الكتاب": float(ep)}, headers=HEADERS)
                        st.success("تم التعديل!")
                        st.rerun()
                with b2:
                    if st.form_submit_button("🗑️ حذف الكتاب نهائياً"):
                        requests.delete(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(er['الكود'])}"}, headers=HEADERS)
                        st.warning("تم الحذف!")
                        st.rerun()

    with tabs[6]:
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
        df_au = get_data("users")
        if not df_au.empty:
            st.dataframe(df_au[["id", "username", "role"]], use_container_width=True, hide_index=True)
            others = [x for x in df_au["username"].tolist() if x != "admin"]
            if others:
                du = st.selectbox("حذف مستخدم:", others)
                if st.button("🗑️ حذف المستخدم"):
                    requests.delete(f"{SUPABASE_URL}/rest/v1/users", params={"username": f"eq.{du}"}, headers=HEADERS)
                    st.rerun()

