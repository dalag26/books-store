import streamlit as st
import pandas as pd
import requests
import io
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
</style>
""", unsafe_allow_html=True)

PROJECT_ID = "duwtjjmvznujvmerbpnw"
SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
SUPABASE_KEY = st.secrets["SUPABASE_KEY"].strip()
APP_URL = "https://streamlit.app"
HEADERS = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json", "Prefer": "return=representation"}

def get_data(table, order=None):
    params = {"select": "*"}
    if order: params["order"] = order
    r = requests.get(f"{SUPABASE_URL}/rest/v1/{table}", params=params, headers=HEADERS)
    return pd.DataFrame(r.json()) if r.ok else pd.DataFrame()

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

# --- شريط علوي مدمج بخط صغير ---
top_info, top_pw, top_out = st.columns([5, 2, 1.5])
with top_info:
    st.markdown(f"<div style='font-size:13px; padding-top:6px; color:#555;'>👤 <b>{user['username']}</b> ({roles_ar.get(role, role)})</div>", unsafe_allow_html=True)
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
with top_out:
    if st.button("🚪 خروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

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

c1, c2, c3, c4 = st.columns(4)
c1.metric("إجمالي الكراتين", f"{int(v_books['عدد الكراتين'].sum()):,}" if not v_books.empty else "0")
c2.metric("إجمالي النسخ", f"{int(v_books['إجمالي النسخ'].sum()):,}" if not v_books.empty else "0")
c3.metric("قيمة المخزون (ريال)", f"{float(v_books['القيمة الإجمالية'].sum()):,.2f}" if not v_books.empty else "0.00")
c4.metric("قيمة المنصرف المعتمد", f"{float(approved_trans['total_value'].sum()):,.2f}" if not approved_trans.empty else "0.00")

if role == "admin" and pending_count > 0:
    st.warning(f"🔔 يوجد لديك **{pending_count}** أمر صرف بانتظار موافقتك في قسم (اعتماد / تراجع الصرف).")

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

if st.session_state.active_tab == "📋 سجل المنصرفات":
    if not v_trans.empty:
        disp_trans = v_trans.copy()
        status_map = {"pending": "⏳ قيد الانتظار", "approved": "✅ معتمد", "reversed": "↩️ تم التراجع"}
        disp_trans["الحالة"] = disp_trans["status"].map(status_map).fillna(disp_trans["status"])
        st.dataframe(disp_trans.drop(columns=["status"], errors="ignore"), use_container_width=True, hide_index=True)
        buf_t = io.BytesIO()
        with pd.ExcelWriter(buf_t, engine='openpyxl') as w: disp_trans.to_excel(w, index=False)
        st.download_button("📥 تحميل سجل المنصرفات", buf_t.getvalue(), f"منصرفات_{sel_lang}.xlsx")
    else:
        st.info("لا توجد عمليات صرف مسجلة.")

if role in ("user", "admin"):
    if st.session_state.active_tab == "📤 طلب أمر صرف":
        st.subheader("📤 إنشاء أمر صرف جديد (يُعتمد من الأدمن)")
        if not df_books.empty:
            s_disp = st.selectbox("اختر الكتاب للصرف:", df_books["label"].tolist(), key="d_sel")
            b_row = df_books[df_books["label"] == s_disp].iloc[0]
            st.info(f"المتوفر بالمستودع: **{b_row['عدد الكراتين']} كرتون** | السعة: **{b_row['الكمية داخل الكرتون']}** | السعر: **{b_row['سعر الكتاب']}**")
            with st.form("f_disp"):
                c_out = st.number_input("عدد الكراتين المطلوب صرفها:", min_value=1, max_value=max(1, int(b_row["عدد الكراتين"])), step=1)
                rec = st.text_input("الجهة المستلمة:")
                if st.form_submit_button("📩 إرسال أمر الصرف للموافقة"):
                    if b_row["عدد الكراتين"] >= c_out:
                        q_o = int(c_out) * int(b_row["الكمية داخل الكرتون"])
                        v_o = round(q_o * float(b_row["سعر الكتاب"]), 2)
                        res_p = requests.post(f"{SUPABASE_URL}/rest/v1/transactions", json={
                            "book_code": int(b_row["الكود"]), "book_name": b_row["اسم الكتاب"], "language": b_row["اللغة"],
                            "cartons_out": int(c_out), "qty_out": q_o, "total_value": v_o, "recipient": rec,
                            "status": "pending", "requested_by": user["username"]
                        }, headers=HEADERS)
                        if res_p.ok:
                            st.success("تم إرسال أمر الصرف بنجاح! وهو الآن بانتظار موافقة الأدمن لخصم الكمية.")
                            st.rerun()
                    else:
                        st.error("الكمية المطلوبة أكبر من المتوفر بالمستودع!")

    if st.session_state.active_tab == "📥 توريد كميات":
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
        if st.button("🚀 تنفيذ الاستيراد الجماعي"):
            sc = int(df_books["الكود"].max()) + 1 if not df_books.empty else 1
            recs = [{"الكود": sc + i, "اسم الكتاب": str(r.get("اسم الكتاب", "")), "نوع الصنف": str(r.get("نوع الصنف", "")), "الموضوع": str(r.get("الموضوع", "")), "اللغة": str(r.get("اللغة", "")), "عدد الكراتين": int(r.get("عدد الكراتين", 0)), "الكمية داخل الكرتون": int(r.get("الكمية داخل الكرتون", 1)), "سعر الكتاب": float(r.get("سعر الكتاب", 0.0))} for i, r in df_x.iterrows()]
            if requests.post(f"{SUPABASE_URL}/rest/v1/books", json=recs, headers=HEADERS).ok:
                st.success(f"تم استيراد {len(recs)} كتاب بنجاح!")
                st.rerun()

if role == "admin" and st.session_state.active_tab == "✅ اعتماد / تراجع الصرف":
    st.subheader("⏳ أوامر صرف بانتظار الموافقة")
    pending_df = df_trans[df_trans["status"] == "pending"] if not df_trans.empty else pd.DataFrame()
    if not pending_df.empty:
        for _, p_row in pending_df.iterrows():
            with st.container(border=True):
                st.write(f"**رقم الطلب:** #{p_row['id']} | **الكتاب:** {p_row['book_name']} (كود: {p_row['book_code']}) | **الكمية:** {p_row['cartons_out']} كرتون ({p_row['qty_out']} نسخة) | **المستلم:** {p_row['recipient']} | **بواسطة:** {p_row.get('requested_by', '')}")
                b_ok, b_rej = st.columns(2)
                with b_ok:
                    if st.button(f"✅ موافقة وخصم من المستودع (#{p_row['id']})", key=f"app_{p_row['id']}"):
                        cur_bk = df_books[df_books["الكود"] == p_row["book_code"]]
                        if not cur_bk.empty and int(cur_bk.iloc[0]["عدد الكراتين"]) >= int(p_row["cartons_out"]):
                            new_qty = int(cur_bk.iloc[0]["عدد الكراتين"]) - int(p_row["cartons_out"])
                            requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(p_row['book_code'])}"}, json={"عدد الكراتين": new_qty}, headers=HEADERS)
                            requests.patch(f"{SUPABASE_URL}/rest/v1/transactions", params={"id": f"eq.{int(p_row['id'])}"}, json={"status": "approved"}, headers=HEADERS)
                            st.success("تم اعتماد الصرف وخصم الكمية بنجاح!")
                            st.rerun()
                        else:
                            st.error("الرصيد المتوفر بالمستودع لم يعد يكفي لإتمام هذا الطلب!")
                with b_rej:
                    if st.button(f"❌ رفض وإلغاء الطلب (#{p_row['id']})", key=f"rej_{p_row['id']}"):
                        requests.delete(f"{SUPABASE_URL}/rest/v1/transactions", params={"id": f"eq.{int(p_row['id'])}"}, headers=HEADERS)
                        st.warning("تم رفض وحذف الطلب.")
                        st.rerun()
    else:
        st.info("لا توجد أوامر صرف معلقة حالياً.")

    st.divider()
    st.subheader("↩️ التراجع عن صرف معتمد (إعادة الكمية للمستودع)")
    app_df = df_trans[df_trans["status"] == "approved"] if not df_trans.empty else pd.DataFrame()
    if not app_df.empty:
        app_df["rev_label"] = "#" + app_df["id"].astype(str) + " | " + app_df["book_name"] + " | " + app_df["cartons_out"].astype(str) + " كرتون | المستلم: " + app_df["recipient"].fillna("")
        sel_rev = st.selectbox("اختر العملية المعتمدة للتراجع عنها:", app_df["rev_label"].tolist())
        rev_row = app_df[app_df["rev_label"] == sel_rev].iloc[0]
        if st.button("↩️ تأكيد التراجع وإرجاع الكراتين للمستودع"):
            cur_bk = df_books[df_books["الكود"] == rev_row["book_code"]]
            if not cur_bk.empty:
                restored_qty = int(cur_bk.iloc[0]["عدد الكراتين"]) + int(rev_row["cartons_out"])
                requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(rev_row['book_code'])}"}, json={"عدد الكراتين": restored_qty}, headers=HEADERS)
            requests.patch(f"{SUPABASE_URL}/rest/v1/transactions", params={"id": f"eq.{int(rev_row['id'])}"}, json={"status": "reversed"}, headers=HEADERS)
            st.success(f"تم التراجع عن العملية #{rev_row['id']} وإرجاع {rev_row['cartons_out']} كرتون إلى رصيد المستودع بنجاح!")
            st.rerun()
    else:
        st.write("لا توجد عمليات صرف معتمدة للتراجع عنها.")

if role == "admin" and st.session_state.active_tab == "✏️ تعديل / حذف الكتب":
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

if role == "admin" and st.session_state.active_tab == "👥 إدارة المستخدمين":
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
