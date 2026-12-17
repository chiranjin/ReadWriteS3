"""Streamlit tester for ReadWriteS3. Run: streamlit run app.py"""
import os
import tempfile

import streamlit as st
from botocore.exceptions import ClientError, NoCredentialsError

import ReadWriteS3 as s3

st.title("S3 upload / download test")
st.caption(f"s3://{s3.BUCKET_NAME}/{s3.S3_FOLDER_LOC}/  ·  {s3.S3_REGION}")

def show_error(err):
    if isinstance(err, NoCredentialsError):
        st.error("No AWS credentials found. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY (and AWS_SESSION_TOKEN if you have one) in the environment.")
    else:
        st.error(f"{type(err).__name__}: {err}")

up_tab, down_tab, list_tab = st.tabs(["Upload", "Download", "List"])

with up_tab:
    f = st.file_uploader("Choose a file (e.g. payment_data_export.csv)")
    if f and st.button("Upload to S3"):
        try:
            with tempfile.TemporaryDirectory() as d:
                path = os.path.join(d, os.path.basename(f.name))
                with open(path, "wb") as out:
                    out.write(f.getbuffer())
                key = s3.upload_file(path)
            st.success(f"Uploaded to {key}")
        except (ClientError, NoCredentialsError, OSError) as err:
            show_error(err)

with down_tab:
    prefix = s3.S3_FOLDER_LOC.strip("/") + "/"
    if st.button("Refresh list") or "names" not in st.session_state:
        try:
            keys = s3.list_keys()
            st.session_state["names"] = [k[len(prefix):] for k in keys if k != prefix]
        except (ClientError, NoCredentialsError) as err:
            st.session_state["names"] = []
            show_error(err)
    names = st.session_state["names"]
    if not names:
        st.info("No files found in the folder.")
    else:
        name = st.selectbox("Select a file", names)
        if st.button("Fetch from S3"):
            try:
                st.session_state["dl"] = (name, s3.read_bytes(name))
            except (ClientError, NoCredentialsError) as err:
                st.session_state.pop("dl", None)
                show_error(err)
        if "dl" in st.session_state:
            n, data = st.session_state["dl"]
            st.write(f"{n}: {len(data):,} bytes")
            st.download_button("Download", data, file_name=n)

        st.divider()
        st.subheader("Delete")
        st.warning(f"Permanently deletes **{name}** from S3.")
        confirm = st.checkbox(f"Yes, delete {name}")
        if st.button("Delete from S3", disabled=not confirm):
            try:
                st.success(f"Deleted {s3.delete_file(name)}")
                st.session_state.pop("dl", None)
                st.session_state["names"] = [x for x in names if x != name]
                st.rerun()
            except (ClientError, NoCredentialsError, ValueError) as err:
                show_error(err)

with list_tab:
    if st.button("List files"):
        try:
            st.write(s3.list_keys() or "(empty)")
        except (ClientError, NoCredentialsError) as err:
            show_error(err)
