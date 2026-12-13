import streamlit as st
import pandas as pd
import pydeck as pdk
import numpy as np
import math

# PROTOTYPE: 08-ui-design.py
# Question: "What should this look like?"
# This is throwaway code for UI exploration. No real APIs.

st.set_page_config(page_title="Letters to Santa AI - Prototype", layout="wide")

st.sidebar.title("🎄 Santa's Workshop")
st.sidebar.info("PROTOTYPE: Exploring UI and Sleigh/Car animation.")

# 1. Base Configuration
base_city = st.sidebar.text_input("Santa's Base", "Rovaniemi, Finland")
scenario = st.sidebar.radio("Scenario", ["Local Delivery (<50km)", "Global Flight (>=50km)", "Naughty/Rejection"])

# 2. Mock Data
scenarios = {
    "Local Delivery (<50km)": {
        "letter": "Dear Santa, I live just down the street in Rovaniemi. I would like a wooden train!",
        "verdict": "NICE",
        "address": "Keskuskuja 1, Rovaniemi",
        "distance": 2.5,
        "mode": "car",
        "products": [
            {"title": "Wooden Train Set", "price": "$29.99", "merchant": "ToysRUs", "img": "https://placehold.co/100x100?text=Train"},
            {"title": "Brio Classic", "price": "$34.00", "merchant": "Amazon", "img": "https://placehold.co/100x100?text=Brio"}
        ]
    },
    "Global Flight (>=50km)": {
        "letter": "Santa! I am in Warsaw, Poland. Can I have a LEGO spaceship and a telescope?",
        "verdict": "NICE",
        "address": "Marszałkowska 1, Warsaw",
        "distance": 1850,
        "mode": "sleigh",
        "products": [
            {"title": "LEGO Starship", "price": "$89.99", "merchant": "LEGO Store", "img": "https://placehold.co/100x100?text=LEGO"},
            {"title": "Refractor Telescope", "price": "$120.00", "merchant": "Celestron", "img": "https://placehold.co/100x100?text=Scope"}
        ]
    },
    "Naughty/Rejection": {
        "letter": "Give me all the money in the world or else!",
        "verdict": "REJECTED",
        "reason": "Don't mess with the Santa. Letters must be festive and kind.",
        "products": []
    }
}

data = scenarios[scenario]

st.title("🎅 Letters to Santa AI")

col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("📬 The Letter")
    with st.container(border=True):
        st.write(f"*{data['letter']}*")
    
    if data['verdict'] == "REJECTED":
        st.error(f"🚫 {data['reason']}")
    else:
        st.success(f"✨ Verdict: {data['verdict']}")
        st.subheader("🎁 Santa's Shopping List")
        for p in data['products']:
            with st.container(border=True):
                c1, c2 = st.columns([1, 3])
                c1.image(p['img'])
                c2.write(f"**{p['title']}**")
                c2.write(f"{p['price']} at {p['merchant']}")
                c2.button("View Product", key=p['title'])

with col2:
    if data['verdict'] != "REJECTED":
        st.subheader(f"🗺️ Delivery Route ({data['mode'].upper()})")
        st.write(f"From: {base_city}")
        st.write(f"To: {data['address']} (~{data['distance']} km)")
        
        # Mocking coordinates
        base_lat, base_lon = 66.5039, 25.7289 # Rovaniemi
        dest_lat, dest_lon = (66.51, 25.75) if data['mode'] == "car" else (52.2297, 21.0122) # Warsaw
        
        # Sleigh Arc vs Car Path
        if data['mode'] == "car":
            # Simple road-like zigzag
            path = [[base_lon, base_lat], [25.73, 66.505], [25.74, 66.508], [dest_lon, dest_lat]]
        else:
            # Simple Arc
            path = [[base_lon, base_lat], [(base_lon+dest_lon)/2, (base_lat+dest_lat)/2 + 5], [dest_lon, dest_lat]]
            
        view_state = pdk.ViewState(latitude=(base_lat+dest_lat)/2, longitude=(base_lon+dest_lon)/2, zoom=12 if data['mode']=="car" else 3)
        
        layer = pdk.Layer(
            "PathLayer",
            [{"path": path, "color": [255, 0, 0]}],
            get_path="path",
            get_color="color",
            width_min_pixels=5,
        )
        
        st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view_state))
        
        st.caption("Commission disclosure: We may earn a commission when you buy through links on this page.")
