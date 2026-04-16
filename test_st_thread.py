import streamlit as st
import threading
import time

if "msg" not in st.session_state:
    st.session_state.msg = "initial"

def background():
    try:
        time.sleep(1)
        st.session_state.msg = "from thread"
    except Exception as e:
        print(f"THREAD ERROR: {e}")

st.write(st.session_state.msg)
if st.button("start"):
    t = threading.Thread(target=background)
    t.start()
    st.rerun()
