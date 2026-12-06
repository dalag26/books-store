import streamlit as st
import pandas as pd
import requests
import io

st.set_page_config(page_title="مستودع الكتب", page_icon="📚", layout="wide")

PROJECT_ID = "duwtjjmvznujvmerbpnw"
SUPABASE_URL = f"https://{PROJECT_ID}.supabase.co"

SUPABASE_KEY = st.secrets["SUPABASE_KEY"].strip()

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation"
}

def load_books():
    api_endpoint = f"{SUPABASE_URL}/rest/v1/books"
    r = requests.get(api_endpoint, params={"select": "*"}, headers=HEADERS)
    if r.status_code != 200:
        st.error(f"رمز الخطأ: {r.status_code} | الرابط: {r.url}")
        st.code(r.text[:500])
        return pd.DataFrame()
    df = pd.DataFrame(r.json())
    if not df.empty:
        df = df.sort_values(by="الكود").reset_index(drop=True)
        df["إجمالي النسخ"] = df["عدد الكراتين"] * df["الكمية داخل الكرتون"]
        df["القيمة الإجمالية"] = (df["إجمالي النسخ"] * df["سعر الكتاب"]).round(2)
    return df

def load_transactions():
    api_endpoint = f"{SUPABASE_URL}/rest/v1/transactions"
    r = requests.get(api_endpoint, params={"select": "*", "order": "created_at.desc"}, headers=HEADERS)
    if r.status_code != 200:
        return pd.DataFrame()
    return pd.DataFrame(r.json())

st.title("📚 نظام إدارة مستودع الكتب")

df_books = load_books()
df_trans = load_transactions()

col1, col2, col3, col4 = st.columns(4)
total_cartons = int(df_books["عدد الكراتين"].sum()) if not df_books.empty else 0
total_copies = int(df_books["إجمالي النسخ"].sum()) if not df_books.empty else 0
total_stock_val = float(df_books["القيمة الإجمالية"].sum()) if not df_books.empty else 0.0
total_spent_val = float(df_trans["total_value"].sum()) if not df_trans.empty else 0.0

col1.metric("إجمالي الكراتين", f"{total_cartons:,}")
col2.metric("إجمالي النسخ المتوفرة", f"{total_copies:,}")
col3.metric("قيمة المخزون الحالي (ريال)", f"{total_stock_val:,.2f}")
col4.metric("قيمة الكتب المنصرفة مجاناً", f"{total_spent_val:,.2f}")

st.divider()

tab1, tab2, tab3, tab4 = st.tabs(["📦 الجرد الحالي", "📤 تسجيل صرف / إهداء", "📥 توريد / إضافة للمستودع", "📋 سجل المنصرفات"])

with tab1:
    st.subheader("قائمة الكتب المتوفرة في المستودع")
    search = st.text_input("🔍 ابحث باسم الكتاب أو اللغة أو الموضوع أو الكود:")
    filtered_df = df_books.copy()
    if search and not filtered_df.empty:
        mask = filtered_df.astype(str).apply(lambda x: x.str.contains(search, case=False, na=False)).any(axis=1)
        filtered_df = filtered_df[mask]
    
    st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    
    if not filtered_df.empty:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            filtered_df.to_excel(writer, index=False, sheet_name='الجرد')
        st.download_button(
            label="📥 تحميل الجرد كملف إكسل",
            data=buffer.getvalue(),
            file_name="جرد_المستودع.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

with tab2:
    st.subheader("تسجيل صرف كتب (توزيع مجاني)")
    if not df_books.empty:
        df_books["label"] = df_books["الكود"].astype(str) + " - " + df_books["اسم الكتاب"] + " (" + df_books["اللغة"].fillna("") + ")"
        selected_label = st.selectbox("اختر الكتاب:", df_books["label"].tolist())
        book_row = df_books[df_books["label"] == selected_label].iloc[0]
        
        st.info(f"المتوفر حالياً: **{book_row['عدد الكراتين']} كرتون** | داخل الكرتون: **{book_row['الكمية داخل الكرتون']} نسخة** | سعر النسخة: **{book_row['سعر الكتاب']} ريال**")
        
        with st.form("dispense_form"):
            cartons_to_dispense = st.number_input("عدد الكراتين المنصرفة:", min_value=1, max_value=int(book_row["عدد الكراتين"]) if book_row["عدد الكراتين"] > 0 else 1, step=1)
            recipient = st.text_input("الجهة المستلمة / اسم المستفيد:")
            submitted = st.form_submit_button("✅ تأكيد الصرف وخصم الكمية")
            
            if submitted:
                if book_row["عدد الكراتين"] < cartons_to_dispense:
                    st.error("الكمية المطلوبة أكبر من المتوفر في المستودع!")
                else:
                    new_cartons = int(book_row["عدد الكراتين"]) - int(cartons_to_dispense)
                    qty_out = int(cartons_to_dispense) * int(book_row["الكمية داخل الكرتون"])
                    val_out = round(qty_out * float(book_row["سعر الكتاب"]), 2)
                    
                    requests.patch(
                        f"{SUPABASE_URL}/rest/v1/books",
                        params={"الكود": f"eq.{int(book_row['الكود'])}"},
                        json={"عدد الكراتين": new_cartons},
                        headers=HEADERS
                    )
                    requests.post(
                        f"{SUPABASE_URL}/rest/v1/transactions",
                        json={
                            "book_code": int(book_row["الكود"]),
                            "book_name": book_row["اسم الكتاب"],
                            "language": book_row["اللغة"],
                            "cartons_out": int(cartons_to_dispense),
                            "qty_out": qty_out,
                            "total_value": val_out,
                            "recipient": recipient
                        },
                        headers=HEADERS
                    )
                    
                    st.success(f"تم صرف {cartons_to_dispense} كرتون ({qty_out} نسخة) بقيمة {val_out} ريال بنجاح!")
                    st.rerun()

with tab3:
    st.subheader("إضافة كراتين لكتاب موجود")
    if not df_books.empty:
        selected_add = st.selectbox("اختر الكتاب المراد تزويده:", df_books["label"].tolist(), key="add_select")
        add_row = df_books[df_books["label"] == selected_add].iloc[0]
        
        with st.form("add_stock_form"):
            cartons_added = st.number_input("عدد الكراتين المضافة:", min_value=1, step=1)
            add_submit = st.form_submit_button("➕ إضافة للمخزون")
            if add_submit:
                updated_cartons = int(add_row["عدد الكراتين"]) + int(cartons_added)
                requests.patch(
                    f"{SUPABASE_URL}/rest/v1/books",
                    params={"الكود": f"eq.{int(add_row['الكود'])}"},
                    json={"عدد الكراتين": updated_cartons},
                    headers=HEADERS
                )
                st.success(f"تمت إضافة {cartons_added} كرتون بنجاح! الرصيد الجديد: {updated_cartons} كرتون.")
                st.rerun()

with tab4:
    st.subheader("سجل الكتب المنصرفة مجاناً")
    if not df_trans.empty:
        st.dataframe(df_trans, use_container_width=True, hide_index=True)
    else:
        st.write("لا توجد عمليات صرف مسجلة حتى الآن.")
