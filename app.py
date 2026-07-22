import streamlit as st
import sqlite3
import os
import base64
from datetime import datetime

# Set up Streamlit Page Configuration
st.set_page_config(
    page_title="Abhay Jewellers | Luxury E-Commerce",
    page_icon="👑",
    layout="wide",
    initial_sidebar_state="collapsed"
)

DB_PATH = "shop_inventory.db"
IMAGES_DIR = "assets/images"

# --- DATABASE MANAGEMENT FUNCTIONS ---

def init_db():
    """Initializes the database and seeds initial values if empty."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            category TEXT,
            image_path TEXT
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            product_id INTEGER PRIMARY KEY,
            stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS shop_metadata (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    
    # Seed shop info
    cursor.execute("INSERT OR REPLACE INTO shop_metadata (key, value) VALUES ('shop_name', 'ABHAY JEWELLERS')")
    cursor.execute("INSERT OR REPLACE INTO shop_metadata (key, value) VALUES ('address', 'SARVODAYA NAGAR LUCKNOW')")
    cursor.execute("INSERT OR REPLACE INTO shop_metadata (key, value) VALUES ('contact', '+91-9876543210')")
    cursor.execute("INSERT OR REPLACE INTO shop_metadata (key, value) VALUES ('timings', '10:00 AM - 08:30 PM (Closed on Tuesdays)')")
    
    # Seed product catalog
    products_seed = [
        (1, 'Imperial Gold Sovereign Ring', 'Crafted in 22kt pure gold, this majestic signet ring features intricate hand-carved filigree patterns, showcasing premium Indian heritage.', 650.00, 'Rings', os.path.join(IMAGES_DIR, 'gold_ring.png')),
        (2, 'Royal Diamond V-Necklace', 'A stellar necklace featuring 5 carats of VVS1 brilliant-cut diamonds handset in a stunning 18kt white gold frame.', 4200.00, 'Necklaces', os.path.join(IMAGES_DIR, 'diamond_necklace.png')),
        (3, 'Platinum Classic Band', 'A sleek, elegant wedding band forged from pure 950 platinum with a brushed satin finish and polished chamfered edges.', 1200.00, 'Rings', os.path.join(IMAGES_DIR, 'platinum_band.png')),
        (4, 'Emerald Drop Earrings', 'Enchanting oval-cut Colombian emeralds framed with round brilliant diamonds, suspended on 18kt yellow gold hooks.', 950.00, 'Earrings', os.path.join(IMAGES_DIR, 'emerald_earrings.png')),
        (5, 'Empress Filigree Bangle', 'An exquisite, thick bridal bangle made of 22kt yellow gold with detailed engraving work and a classic secure clasp.', 1850.00, 'Bangles', os.path.join(IMAGES_DIR, 'gold_bangle.png'))
    ]
    
    cursor.executemany("""
        INSERT OR IGNORE INTO products (id, name, description, price, category, image_path)
        VALUES (?, ?, ?, ?, ?, ?)
    """, products_seed)
    
    # Seed stock inventory levels
    inventory_seed = [
        (1, 15),
        (2, 5),
        (3, 20),
        (4, 8),
        (5, 10)
    ]
    
    cursor.executemany("""
        INSERT OR IGNORE INTO inventory (product_id, stock_quantity)
        VALUES (?, ?)
    """, inventory_seed)
    
    conn.commit()
    conn.close()

def get_db_connection():
    """Returns a SQLite connection with a high timeout to prevent locking conflicts."""
    return sqlite3.connect(DB_PATH, timeout=10)

def get_products():
    """Fetches products joined with their current inventory quantities."""
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.id, p.name, p.description, p.price, p.category, p.image_path, i.stock_quantity
        FROM products p
        JOIN inventory i ON p.id = i.product_id
        ORDER BY p.id ASC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_shop_metadata():
    """Fetches shop settings as a dictionary."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM shop_metadata")
    data = dict(cursor.fetchall())
    conn.close()
    return data

def purchase_product(product_id, quantity=1):
    """Executes a transaction-safe stock deduction using immediate write locks."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # SQLite transaction lock to block other concurrent writes immediately
        cursor.execute("BEGIN IMMEDIATE TRANSACTION")
        
        cursor.execute("SELECT stock_quantity FROM inventory WHERE product_id = ?", (product_id,))
        row = cursor.fetchone()
        
        if not row:
            return False, "Product not found in inventory."
            
        current_stock = row[0]
        
        if current_stock < quantity:
            return False, f"Insufficient stock. Only {current_stock} remaining."
            
        # Deduct inventory
        cursor.execute("""
            UPDATE inventory 
            SET stock_quantity = stock_quantity - ?, updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
        """, (quantity, product_id))
        
        conn.commit()
        return True, current_stock - quantity
    except sqlite3.Error as e:
        conn.rollback()
        return False, f"Database transaction error: {str(e)}"
    finally:
        conn.close()

def reset_inventory():
    """Resets inventory levels back to seed levels for easy testing."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("BEGIN IMMEDIATE TRANSACTION")
        cursor.execute("UPDATE inventory SET stock_quantity = 15 WHERE product_id = 1")
        cursor.execute("UPDATE inventory SET stock_quantity = 5 WHERE product_id = 2")
        cursor.execute("UPDATE inventory SET stock_quantity = 20 WHERE product_id = 3")
        cursor.execute("UPDATE inventory SET stock_quantity = 8 WHERE product_id = 4")
        cursor.execute("UPDATE inventory SET stock_quantity = 10 WHERE product_id = 5")
        conn.commit()
        return True
    except sqlite3.Error:
        conn.rollback()
        return False
    finally:
        conn.close()

# --- UTILITIES ---

def get_image_base64(path):
    """Reads a local image and converts it to a base64 Data URI for custom HTML cards."""
    if os.path.exists(path):
        try:
            with open(path, "rb") as image_file:
                encoded = base64.b64encode(image_file.read()).decode()
                return f"data:image/png;base64,{encoded}"
        except Exception:
            pass
    # Unsplash placeholder fallback if image file is missing
    return "https://images.unsplash.com/photo-1599643478518-a784e5dc4c8f?auto=format&fit=crop&q=80&w=600"

# --- SETUP AND INITS ---
init_db()
shop_info = get_shop_metadata()

# Initialize streamlit session state logs if not present
if "purchase_logs" not in st.session_state:
    st.session_state.purchase_logs = []

# --- STYLING INJECTION (Luxury Charcoal and Gold Theme) ---
st.markdown("""
<style>
    /* Global Background and Typography Overrides */
    .stApp {
        background-color: #0A0A0C !important;
        color: #E5E7EB !important;
        font-family: 'Inter', sans-serif !important;
    }
    
    /* Hide Default Streamlit Elements for Cleanliness */
    #MainMenu, footer, header {visibility: hidden;}
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 3rem !important;
    }

    /* Luxury Custom Header */
    .brand-container {
        background: #111115;
        border-bottom: 1px solid #282835;
        padding: 1.25rem 2.5rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 2rem;
        border-radius: 8px;
    }
    .brand-left {
        display: flex;
        align-items: center;
        gap: 1rem;
    }
    .brand-title {
        font-family: 'Playfair Display', serif;
        font-size: 1.85rem;
        font-weight: 700;
        color: #FFFFFF;
        margin: 0;
        letter-spacing: 2px;
        line-height: 1.2;
    }
    .brand-subtitle {
        font-size: 0.8rem;
        color: #D4AF37;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin: 0;
        margin-top: 2px;
    }
    .live-indicator {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        padding: 0.45rem 1rem;
        border-radius: 9999px;
        font-size: 0.75rem;
        font-weight: 600;
        letter-spacing: 0.5px;
        border: 1px solid #10B981;
        color: #10B981;
        background-color: rgba(16, 185, 129, 0.1);
    }
    .live-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background-color: #10B981;
        box-shadow: 0 0 8px #10B981;
        animation: pulse-dot 1.8s infinite;
    }

    @keyframes pulse-dot {
        0% { transform: scale(0.95); opacity: 0.5; }
        50% { transform: scale(1.15); opacity: 1; box-shadow: 0 0 12px #10B981; }
        100% { transform: scale(0.95); opacity: 0.5; }
    }

    /* Hero Banner */
    .hero-banner {
        background-image: linear-gradient(135deg, #181822 0%, #0c0c10 100%);
        border: 1px solid #282835;
        border-radius: 12px;
        padding: 3rem 2.5rem;
        text-align: center;
        margin-bottom: 2.5rem;
        position: relative;
        overflow: hidden;
    }
    .hero-banner::before {
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0; bottom: 0;
        background: radial-gradient(circle at center, rgba(212, 175, 55, 0.08) 0%, transparent 70%);
        pointer-events: none;
    }
    .hero-pretitle {
        color: #D4AF37;
        font-size: 0.85rem;
        font-weight: 700;
        letter-spacing: 4px;
        text-transform: uppercase;
        margin-bottom: 0.75rem;
        display: block;
    }
    .hero-title {
        font-family: 'Playfair Display', serif;
        font-size: 2.5rem;
        font-weight: 700;
        color: #FFFFFF;
        margin-bottom: 1rem;
    }
    .hero-desc {
        color: #9CA3AF;
        font-size: 1rem;
        max-width: 750px;
        margin: 0 auto 1.5rem auto;
        line-height: 1.6;
    }
    .hero-meta {
        font-size: 0.85rem;
        color: #9CA3AF;
        display: flex;
        justify-content: center;
        gap: 1.5rem;
        border-top: 1px solid #282835;
        padding-top: 1rem;
        max-width: 450px;
        margin: 0 auto;
    }

    /* Product Grid Layout */
    .grid-title-container {
        border-bottom: 1px solid #282835;
        padding-bottom: 0.75rem;
        margin-bottom: 2rem;
        display: flex;
        justify-content: space-between;
        align-items: flex-end;
    }
    .grid-title {
        font-family: 'Playfair Display', serif;
        font-size: 1.75rem;
        font-weight: 600;
        color: #FFFFFF;
    }
    .grid-subtitle {
        font-size: 0.85rem;
        color: #D4AF37;
    }

    /* Product Cards CSS */
    .prod-card {
        background-color: #18181F;
        border: 1px solid #282835;
        border-radius: 12px;
        overflow: hidden;
        margin-bottom: 1.5rem;
        transition: transform 0.3s ease, border-color 0.3s ease;
    }
    .prod-card:hover {
        border-color: #D4AF37;
        box-shadow: 0 4px 20px rgba(212, 175, 55, 0.1);
    }
    .prod-img-box {
        position: relative;
        aspect-ratio: 4/3;
        overflow: hidden;
        background-color: #121217;
        border-bottom: 1px solid #282835;
    }
    .prod-img {
        width: 100%;
        height: 100%;
        object-fit: cover;
    }
    .prod-badge {
        position: absolute;
        top: 0.75rem;
        left: 0.75rem;
        background-color: rgba(10, 10, 12, 0.85);
        border: 1px solid #D4AF37;
        color: #D4AF37;
        font-size: 0.65rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1px;
        padding: 0.25rem 0.5rem;
        border-radius: 4px;
    }
    .prod-details {
        padding: 1.25rem;
    }
    .prod-name {
        font-family: 'Playfair Display', serif;
        font-size: 1.15rem;
        color: #FFFFFF;
        margin-bottom: 0.5rem;
    }
    .prod-desc {
        font-size: 0.8rem;
        color: #9CA3AF;
        line-height: 1.5;
        height: 75px;
        overflow: hidden;
        margin-bottom: 1rem;
    }
    .prod-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 1rem;
    }
    .prod-price {
        font-size: 1.25rem;
        font-weight: 700;
        color: #FFFFFF;
        font-family: 'Playfair Display', serif;
    }
    .stock-tag {
        font-size: 0.7rem;
        font-weight: 600;
        padding: 0.25rem 0.6rem;
        border-radius: 4px;
        border: 1px solid transparent;
    }
    .stock-in {
        color: #10B981;
        border-color: #10B981;
        background-color: rgba(16, 185, 129, 0.1);
    }
    .stock-low {
        color: #F59E0B;
        border-color: #F59E0B;
        background-color: rgba(245, 158, 11, 0.1);
    }
    .stock-out {
        color: #EF4444;
        border-color: #EF4444;
        background-color: rgba(239, 68, 68, 0.1);
    }

    /* Purchase button overriding */
    .stButton>button {
        width: 100% !important;
        background: linear-gradient(135deg, #D4AF37 0%, #C5A028 100%) !important;
        color: #0A0A0C !important;
        border: none !important;
        font-weight: 700 !important;
        font-size: 0.85rem !important;
        padding: 0.5rem 1rem !important;
        border-radius: 6px !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease !important;
    }
    .stButton>button:hover {
        transform: scale(1.02);
        box-shadow: 0 4px 15px rgba(212, 175, 55, 0.3) !important;
    }
    .stButton>button:active {
        transform: scale(0.98);
    }
    .stButton>button:disabled {
        background: #282835 !important;
        color: #9CA3AF !important;
        cursor: not-allowed !important;
        box-shadow: none !important;
        transform: none !important;
    }

    /* Admin resetting button */
    .reset-btn>div>button {
        background: transparent !important;
        border: 1px solid #282835 !important;
        color: #9CA3AF !important;
        font-size: 0.75rem !important;
        font-weight: 500 !important;
    }
    .reset-btn>div>button:hover {
        border-color: #EF4444 !important;
        color: #EF4444 !important;
        box-shadow: none !important;
    }

    /* Logger Section */
    .logger-container {
        margin-top: 3.5rem;
        background-color: #111115;
        border: 1px solid #282835;
        border-radius: 8px;
        padding: 1.25rem;
    }
    .logger-title-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid #282835;
        padding-bottom: 0.5rem;
        margin-bottom: 0.75rem;
    }
    .logger-title {
        font-family: 'Playfair Display', serif;
        font-size: 1.05rem;
        color: #FFFFFF;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .logger-console {
        background-color: rgba(0,0,0,0.3);
        border: 1px solid rgba(255,255,255,0.03);
        border-radius: 6px;
        padding: 0.75rem;
        height: 150px;
        overflow-y: auto;
        font-family: monospace;
        font-size: 0.8rem;
    }
    .log-row {
        display: flex;
        gap: 0.5rem;
        margin-bottom: 0.35rem;
    }
    .log-time { color: #9CA3AF; }
    .log-tag { color: #D4AF37; font-weight: bold; }
    .log-msg { color: #E5E7EB; }
    .no-log { color: #9CA3AF; text-align: center; padding: 2rem 0; }
</style>
""", unsafe_allow_html=True)

# --- BRAND HEADER ---
st.markdown(f"""
<div class="brand-container">
    <div class="brand-left">
        <span style="font-size: 2.25rem;">👑</span>
        <div>
            <h1 class="brand-title">{shop_info.get('shop_name', 'ABHAY JEWELLERS')}</h1>
            <p class="brand-subtitle">{shop_info.get('address', 'SARVODAYA NAGAR LUCKNOW')}</p>
        </div>
    </div>
    <div class="live-indicator">
        <div class="live-dot"></div>
        DB Live Sync Active
    </div>
</div>
""", unsafe_allow_html=True)

# --- HERO SECTION ---
st.markdown("""
<div class="hero-banner">
    <span class="hero-pretitle">Exquisite Heritage Collections</span>
    <h2 class="hero-title">Real-Time Inventory Tracking</h2>
    <p class="hero-desc">
        Explore our curated collection of fine jewelry. Any purchase made here or in another open window will instantly 
        reflect in the inventory stock counts in real-time, utilizing atomic database transaction locks.
    </p>
    <div class="hero-meta">
        <span>📞 +91-9876543210</span>
        <span class="bullet-separator">•</span>
        <span>🕒 10:00 AM - 08:30 PM (Closed Tuesdays)</span>
    </div>
</div>
""", unsafe_allow_html=True)

# --- GRID HEADER TITLE ---
st.markdown("""
<div class="grid-title-container">
    <h3 class="grid-title">Exclusive Showcases</h3>
    <span class="grid-subtitle">Autosync enabled (Runs every 2s)</span>
</div>
""", unsafe_allow_html=True)

# --- PRODUCT INVENTORY DISPLAY AREA (Fragment for real-time auto-reloading) ---
# Streamlit fragment auto-refreshes every 2 seconds. Any query to database will reload
# the inventory state inside this block without full page reload.

@st.fragment(run_every=2)
def product_showcase():
    products_list = get_products()
    
    # Create 3-column layout
    cols = st.columns(3)
    
    for index, prod in enumerate(products_list):
        col = cols[index % 3]
        
        # Determine stock level badges
        stock = prod['stock_quantity']
        if stock <= 0:
            stock_html = '<span class="stock-tag stock-out">Sold Out</span>'
            btn_disabled = True
            btn_label = "Out of Stock"
        elif stock <= 5:
            stock_html = f'<span class="stock-tag stock-low">Only {stock} left</span>'
            btn_disabled = False
            btn_label = "Simulate Purchase"
        else:
            stock_html = f'<span class="stock-tag stock-in">{stock} In Stock</span>'
            btn_disabled = False
            btn_label = "Simulate Purchase"
            
        # Get Image base64 string
        img_base64 = get_image_base64(prod['image_path'])
        
        with col:
            # Custom styled HTML Card
            st.markdown(f"""
            <div class="prod-card">
                <div class="prod-img-box">
                    <img src="{img_base64}" class="prod-img">
                    <span class="prod-badge">{prod['category']}</span>
                </div>
                <div class="prod-details">
                    <h4 class="prod-name">{prod['name']}</h4>
                    <p class="prod-desc">{prod['description']}</p>
                    <div class="prod-row">
                        <span class="prod-price">${prod['price']:,.2f}</span>
                        {stock_html}
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Action button. Streamlit handles column buttons through custom key names
            btn_key = f"buy_btn_{prod['id']}"
            if st.button(btn_label, key=btn_key, disabled=btn_disabled):
                # Trigger transaction
                success, result = purchase_product(prod['id'], 1)
                if success:
                    # Append purchase log
                    log_entry = {
                        "time": datetime.now().strftime("%H:%M:%S"),
                        "product": prod['name'],
                        "qty": 1,
                        "new_stock": result
                    }
                    st.session_state.purchase_logs.insert(0, log_entry)
                    st.toast(f"✨ Purchase Successful: 1x {prod['name']} deducted from DB!")
                    # Force rerun to update all local components immediately
                    st.rerun()
                else:
                    st.error(result)

# Render the self-updating product catalog
product_showcase()

# --- REAL-TIME RECENT LOGS SECTION ---
st.markdown("""
<div class="logger-container">
    <div class="logger-title-row">
        <div class="logger-title">
            <span style="display:inline-block; width:10px; height:10px; border-radius:50%; background:#D4AF37;"></span>
            Recent Transaction Logs
        </div>
        <span style="font-size:0.75rem; color:#9CA3AF;">Updates live upon purchases</span>
    </div>
</div>
""", unsafe_allow_html=True)

# Render actual logs
if len(st.session_state.purchase_logs) == 0:
    st.markdown('<div class="logger-console"><div class="no-log">No recent transactions. Click "Simulate Purchase" on any item.</div></div>', unsafe_allow_html=True)
else:
    log_rows_html = ""
    for log in st.session_state.purchase_logs[:10]: # Limit to 10 logs
        log_rows_html += f"""
        <div class="log-row">
            <span class="log-time">[{log['time']}]</span>
            <span class="log-tag">DB UPDATE:</span>
            <span class="log-msg">Purchased 1x '{log['product']}'. Database stock decremented to {log['new_stock']}.</span>
        </div>
        """
    st.markdown(f'<div class="logger-console">{log_rows_html}</div>', unsafe_allow_html=True)

# --- RESET PANEL ---
st.markdown("<br><br>", unsafe_allow_html=True)
col_l, col_r = st.columns([8, 2])
with col_r:
    st.markdown('<div class="reset-btn">', unsafe_allow_html=True)
    if st.button("Reset DB Levels", key="reset_db_btn"):
        if reset_inventory():
            st.session_state.purchase_logs = []
            st.toast("🔄 Inventory levels reset to default values!")
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)
