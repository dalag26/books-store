import streamlit as st
import pandas as pd
import requests
import io
import barcode
from barcode.writer import ImageWriter
from st_keyup import st_keyup

st.set_page_config(page_title="مستودع الكتب", page_icon="📚", layout="wide")

PROJECT_ID = "duwtjjmvznujvmerbpnw"
SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"
SUPABASE_KEY = st.secrets["SUPABASE_KEY"].strip()
APP_URL = "https://streamlit.app"  # ضع رابط موقعك الفعلي هنا إذا كان مختلفاً

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation"
}

# --- دوال قاعدة البيانات ---
def load_users():
    r = requests.get(f"{SUPABASE_URL}/rest/v1/users", params={"select": "*"}, headers=HEADERS)
    return pd.DataFrame(r.json()) if r.status_code == 200 else pd.DataFrame()

def load_books():
    r = requests.get(f"{SUPABASE_URL}/rest/v1/books", params={"select": "*"}, headers=HEADERS)
    if r.status_code != 200:
        return pd.DataFrame()
    df = pd.DataFrame(r.json())
    if not df.empty:
        df = df.sort_values(by="الكود").reset_index(drop=True)
        df["إجمالي النسخ"] = df["عدد الكراتين"] * df["الكمية داخل الكرتون"]
        df["القيمة الإجمالية"] = (df["إجمالي النسخ"] * df["سعر الكتاب"]).round(2)
    return df

def load_transactions():
    r = requests.get(f"{SUPABASE_URL}/rest/v1/transactions", params={"select": "*", "order": "created_at.desc"}, headers=HEADERS)
    return pd.DataFrame(r.json()) if r.status_code == 200 else pd.DataFrame()

def generate_barcode_image(code_val):
    EAN = barcode.get_barcode_class('code128')
    rv = io.BytesIO()
    EAN(str(code_val), writer=ImageWriter()).write(rv)
    return rv.getvalue()

# --- شاشة تسجيل الدخول ---
if "user" not in st.session_state:
    st.session_state.user = None

if not st.session_state.user:
    st.title("🔒 تسجيل الدخول - نظام إدارة مستودع الكتب")
    col_l, _ = st.columns([1, 2])
    with col_l:
        with st.form("login_form"):
            uname = st.text_input("اسم المستخدم:")
            pword = st.text_input("كلمة المرور:", type="password")
            if st.form_submit_button("دخول"):
                df_u = load_users()
                if not df_u.empty:
                    match = df_u[(df_u["username"] == uname.strip()) & (df_u["password"] == pword.strip())]
                    if not match.empty:
                        st.session_state.user = match.iloc[0].to_dict()
                        st.rerun()
                st.error("اسم المستخدم أو كلمة المرور غير صحيحة!")
    st.stop()

current_user = st.session_state.user
role = current_user["role"]  # admin, user, viewer

role_names_ar = {"admin": "أدمن (مدير النظام)", "user": "مستخدم", "viewer": "مشاهد"}

# --- القائمة الجانبية ---
with st.sidebar:
    st.success(f"مرحباً: **{current_user['username']}**")
    st.info(f"الصلاحية: **{role_names_ar.get(role, role)}**")
    if st.button("🚪 تسجيل الخروج", use_container_width=True):
        st.session_state.user = None
        st.rerun()

st.title("📚 نظام إدارة مستودع الكتب")

df_books = load_books()
df_trans = load_transactions()

# --- فلتر اللغة في الصفحة الرئيسية وتحديث الإحصائيات ---
languages_list = ["الكل"] + sorted(df_books["اللغة"].dropna().unique().tolist()) if not df_books.empty else ["الكل"]
selected_lang = st.selectbox("🌐 تصفية وتقرير حسب اللغة:", languages_list)

if selected_lang != "الكل" and not df_books.empty:
    view_books = df_books[df_books["اللغة"] == selected_lang].copy()
    view_trans = df_trans[df_trans["language"] == selected_lang].copy() if not df_trans.empty else pd.DataFrame()
else:
    view_books = df_books.copy()
    view_trans = df_trans.copy()

# --- ملخص الإحصائيات (يتحدث تلقائياً حسب اللغة المختارة) ---
col1, col2, col3, col4 = st.columns(4)
total_cartons = int(view_books["عدد الكراتين"].sum()) if not view_books.empty else 0
total_copies = int(view_books["إجمالي النسخ"].sum()) if not view_books.empty else 0
total_stock_val = float(view_books["القيمة الإجمالية"].sum()) if not view_books.empty else 0.0
total_spent_val = float(view_trans["total_value"].sum()) if not view_trans.empty else 0.0

col1.metric("إجمالي الكراتين", f"{total_cartons:,}")
col2.metric("إجمالي النسخ المتوفرة", f"{total_copies:,}")
col3.metric("قيمة المخزون (ريال)", f"{total_stock_val:,.2f}")
col4.metric("قيمة المنصرف مجاناً (ريال)", f"{total_spent_val:,.2f}")

st.divider()

# --- بناء التبويبات حسب الصلاحية ---
tabs_titles = ["📦 الجرد والباركود", "📋 سجل المنصرفات"]
if role in ["user", "admin"]:
    tabs_titles += ["📤 تسجيل صرف", "📥 توريد كميات", "➕ إضافة كتاب / استيراد إكسل"]
if role == "admin":
    tabs_titles += ["✏️ تعديل / حذف الكتب", "👥 إدارة المستخدمين"]

tabs = st.tabs(tabs_titles)

# 1. الجرد والباركود (متاح للجميع)
with tabs[0]:
    st.subheader(f"قائمة الكتب ({selected_lang})")
    search = st_keyup("🔍 ابحث فوراً (اكتب أي حرف من اسم الكتاب أو الموضوع أو الكود دون ضغط Enter):", key="live_search")
    
    filtered_df = view_books.copy()
    if search and not filtered_df.empty:
        mask = filtered_df.astype(str).apply(lambda x: x.str.contains(search, case=False, na=False)).any(axis=1)
        filtered_df = filtered_df[mask]
    
    st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    
    col_dl, col_bc = st.columns([1, 2])
    with col_dl:
        if not filtered_df.empty:
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                filtered_df.to_excel(writer, index=False, sheet_name='التقرير')
            st.download_button(
                label=f"📥 تحميل تقرير ({selected_lang}) إكسل",
                data=buffer.getvalue(),
                file_name=f"تقرير_المستودع_{selected_lang}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
    with col_bc:
        if not filtered_df.empty:
            with st.expander("🏷️ عرض وطباعة الباركود لكتاب"):
                bc_options = filtered_df["الكود"].astype(str) + " - " + filtered_df["اسم الكتاب"]
                sel_bc = st.selectbox("اختر الكتاب لعرض الباركود:", bc_options.tolist(), key="bc_sel")
                bc_code = sel_bc.split(" - ")[0]
                bc_img = generate_barcode_image(bc_code)
                st.image(bc_img, caption=f"باركود الكود: {bc_code}", width=250)
                st.download_button("⬇️ تحميل صورة الباركود", data=bc_img, file_name=f"barcode_{bc_code}.png", mime="image/png")

# 2. سجل المنصرفات (متاح للجميع)
with tabs[1]:
    st.subheader(f"سجل الكتب المنصرفة مجاناً ({selected_lang})")
    if not view_trans.empty:
        st.dataframe(view_trans, use_container_width=True, hide_index=True)
        buf_t = io.BytesIO()
        with pd.ExcelWriter(buf_t, engine='openpyxl') as writer:
            view_trans.to_excel(writer, index=False, sheet_name='المنصرفات')
        st.download_button("📥 تحميل سجل المنصرفات إكسل", data=buf_t.getvalue(), file_name=f"سجل_المنصرفات_{selected_lang}.xlsx")
    else:
        st.write("لا توجد عمليات صرف مسجلة.")

# --- صلاحيات المستخدم والأدمن ---
if role in ["user", "admin"]:
    # 3. تسجيل صرف
    with tabs[2]:
        st.subheader("تسجيل صرف كتب (توزيع مجاني)")
        if not df_books.empty:
            df_books["label"] = df_books["الكود"].astype(str) + " - " + df_books["اسم الكتاب"] + " (" + df_books["اللغة"].fillna("") + ")"
            selected_label = st.selectbox("اختر الكتاب:", df_books["label"].tolist())
            book_row = df_books[df_books["label"] == selected_label].iloc[0]
            st.info(f"المتوفر: **{book_row['عدد الكراتين']} كرتون** | داخل الكرتون: **{book_row['الكمية داخل الكرتون']} نسخة** | سعر النسخة: **{book_row['سعر الكتاب']} ريال**")
            
            with st.form("dispense_form"):
                cartons_out = st.number_input("عدد الكراتين المنصرفة:", min_value=1, max_value=max(1, int(book_row["عدد الكراتين"])), step=1)
                recipient = st.text_input("الجهة المستلمة:")
                if st.form_submit_button("✅ تأكيد الصرف"):
                    if book_row["عدد الكراتين"] < cartons_out:
                        st.error("الكمية المطلوبة أكبر من المتوفر!")
                    else:
                        new_c = int(book_row["عدد الكراتين"]) - int(cartons_out)
                        qty_o = int(cartons_out) * int(book_row["الكمية داخل الكرتون"])
                        val_o = round(qty_o * float(book_row["سعر الكتاب"]), 2)
                        requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(book_row['الكود'])}"}, json={"عدد الكراتين": new_c}, headers=HEADERS)
                        requests.post(f"{SUPABASE_URL}/rest/v1/transactions", json={
                            "book_code": int(book_row["الكود"]), "book_name": book_row["اسم الكتاب"], "language": book_row["اللغة"],
                            "cartons_out": int(cartons_out), "qty_out": qty_o, "total_value": val_o, "recipient": recipient
                        }, headers=HEADERS)
                        st.success("تم الصرف بنجاح!")
                        st.rerun()

    # 4. توريد كميات
    with tabs[3]:
        st.subheader("إضافة كراتين لكتاب موجود")
        if not df_books.empty:
            selected_add = st.selectbox("اختر الكتاب:", df_books["label"].tolist(), key="add_sel")
            add_row = df_books[df_books["label"] == selected_add].iloc[0]
            with st.form("add_stock_form"):
                c_added = st.number_input("عدد الكراتين المضافة:", min_value=1, step=1)
                if st.form_submit_button("➕ إضافة للمخزون"):
                    upd_c = int(add_row["عدد الكراتين"]) + int(c_added)
                    requests.patch(f"{SUPABASE_URL}/rest/v1/books", params={"الكود": f"eq.{int(add_row['الكود'])}"}, json={"عدد الكراتين": upd_c}, headers=HEADERS)
                    st.success(f"تمت الإضافة! الرصيد الجديد: {upd_c} كرتون.")
                    st.rerun()

    # 5. إضافة كتاب جديد / استيراد جماعي
    with tabs[4]:
