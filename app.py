import streamlit as st
import json
import base64
import db
import html
import io
import re
from datetime import datetime
from invoice import generate_invoice_pdf, order_totals
from login import init_login, show_login_page, get_logged_in_user, logout_user
from chatbot import get_chat_response, warmup
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="STYLEHUB",
    page_icon="🛍️",
    layout="wide"
)

# Ensure database tables exist
db.create_tables()

# ================= CSS =================

st.markdown("""
<style>

#MainMenu, footer, header {
    visibility: hidden;
}

.block-container {
    max-width: 1500px;
    padding-top: 1rem;
    padding-bottom: 5rem;
}

.stApp {
    background:
        radial-gradient(circle at 10% 10%, #eee5ff 0%, transparent 35%),
        radial-gradient(circle at 90% 80%, #ffe9f3 0%, transparent 35%),
        #ffffff;
    color: #111111;
}

html, body, [class*="css"] {
    font-family: sans-serif;
}

/* Navbar */

.brand {
    font-size: 28px;
    font-weight: 900;
    letter-spacing: 2px;
    color: #111111;
}

.nav-item {
    text-align: center;
    font-size: 14px;
    font-weight: 500;
    padding-top: 10px;
    color: #333333;
}

/* Hero */

.hero {
    padding: 60px 10px;
    margin: 20px 0;
}

.hero-title {
    font-size: 50px;
    font-weight: 900;
    line-height: 1.15;
    color: #111111;
}

.hero-description {
    font-size: 17px;
    color: #555555;
    margin-top: 20px;
}

/* Collection */

.section-title {
    font-size: 30px;
    font-weight: 800;
    color: #111111;
    margin-bottom: 10px;
}

/* Product */

.product-name {
    font-size: 17px;
    font-weight: 700;
    color: #111111;
}

.product-price {
    font-size: 16px;
    font-weight: 600;
    color: #333333;
}

/* Buttons */

.stButton > button {
    border-radius: 10px;
    border: 1px solid #111111;
    transition: 0.2s;
}

.stButton > button:hover {
    background-color: #111111;
    color: white;
}

/* Images */

[data-testid="stImage"] img {
    border-radius: 15px;
}

/* Highlighted words (marker style) */

.mark {
    background: linear-gradient(transparent 55%, #f6b8cb 55%);
    padding: 0 6px;
}

.shop-btn {
    display: inline-block;
    margin-top: 22px;
    padding: 12px 30px;
    background: #111111;
    color: #ffffff !important;
    font-weight: 700;
    font-size: 14px;
    letter-spacing: 1px;
    border-radius: 8px;
    text-decoration: none !important;
}

.section-title .mark {
    padding: 0 4px;
}

/* Product cards: every card has the same size */

.pcard-img {
    width: 100%;
    aspect-ratio: 3 / 4;
    overflow: hidden;
    border-radius: 18px;
    background: #f3e6ec;
}

.pcard-img img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: top;
    display: block;
}

.pcard-noimg {
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #8f3456;
    font-size: 13px;
}

.pcard-name {
    margin-top: 12px;
    font-size: 17px;
    font-weight: 700;
    color: #111111;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.pcard-price {
    margin-top: 2px;
    height: 24px;
    font-size: 16px;
    font-weight: 600;
    color: #333333;
    white-space: nowrap;
}

.pcard-info {
    height: 20px;
    margin-bottom: 8px;
    font-size: 13px;
    color: #666666;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

/* Cart */

.cart-box {
    padding: 20px;
    background: #f7f3ff;
    border-radius: 15px;
}

</style>
""", unsafe_allow_html=True)


warmup()  # load models once (cached), so first chat answer is fast


# ================= SESSION STATE =================

if "cart" not in st.session_state:
    st.session_state.cart = {}

if "messages" not in st.session_state:
    st.session_state.messages = []

if "checkout_product" not in st.session_state:
    st.session_state.checkout_product = None

if "order_done" not in st.session_state:
    st.session_state.order_done = None      # holds the placed order + pdf bytes

if "checkout_error" not in st.session_state:
    st.session_state.checkout_error = ""

if "account_menu" not in st.session_state:
    st.session_state.account_menu = None

# ================= LOGIN =================

st.session_state.setdefault("page", "shop")
st.session_state.setdefault("auth_mode", "login")
st.session_state.setdefault("auth_message", "")
st.session_state.setdefault("user", None)

# the shop is only shown to a logged in user; everyone else sees the login page
if not get_logged_in_user():
    show_login_page()
    st.stop()


# ================= LOAD USER CONVERSATION FROM DB =================

logged_user = get_logged_in_user()
if "chat_id" not in st.session_state or st.session_state.get("chat_user_id") != logged_user["id"]:
    user_chats = db.get_user_chats(logged_user["id"])
    if user_chats:
        st.session_state.chat_id = user_chats[0]["id"]
        st.session_state.messages = db.get_chat_messages(st.session_state.chat_id)
    else:
        st.session_state.chat_id = db.new_chat(logged_user["id"], title="New Chat")
        st.session_state.messages = []
    st.session_state.chat_user_id = logged_user["id"]


def handle_logout():
    st.session_state.pop("chat_id", None)
    st.session_state.pop("chat_user_id", None)
    st.session_state.messages = []
    logout_user()


# ================= LOAD PRODUCTS =================

with open(BASE_DIR / "products.json", "r", encoding="utf-8") as file:
    products = json.load(file)


# ================= HELPER FUNCTIONS =================

def add_to_cart(product):

    product_id = str(product["product_id"])

    if product_id in st.session_state.cart:

        st.session_state.cart[product_id]["quantity"] += 1

    else:

        st.session_state.cart[product_id] = {
            "product": product,
            "quantity": 1
        }


def cart_count():

    return sum(
        item["quantity"]
        for item in st.session_state.cart.values()
    )


def final_price(product):
    """Price after discount."""
    price = product["price"]
    discount = product.get("discount", 0) or 0
    return round(price - price * discount / 100)


def cart_total():

    total = 0

    for item in st.session_state.cart.values():

        total += final_price(item["product"]) * item["quantity"]

    return total


@st.cache_data(show_spinner=False)
def image_as_base64(path_text, modified_time):
    """Read the picture once, shrink it and keep it in memory (cached)."""
    from PIL import Image

    img = Image.open(path_text).convert("RGB")
    img.thumbnail((600, 800))
    buffer = io.BytesIO()
    img.save(buffer, "JPEG", quality=82)
    return base64.b64encode(buffer.getvalue()).decode()


def product_image_html(product):
    """Picture inside a fixed 3:4 frame, so all products look the same size."""
    image_path = Path(str(product.get("image", "")))
    if not image_path.is_absolute():
        image_path = BASE_DIR / image_path

    if image_path.exists():
        data = image_as_base64(str(image_path), image_path.stat().st_mtime)
        inner = f'<img src="data:image/jpeg;base64,{data}">'
    else:
        inner = '<div class="pcard-noimg">Image not found</div>'

    return f'<div class="pcard-img">{inner}</div>'


# ================= NAVBAR =================

nav1, nav2, nav3, nav4, nav5, nav6, nav7 = st.columns([2.6, 0.9, 0.9, 1.2, 0.8, 1.2, 1])

with nav1:
    st.markdown(
        '<div class="brand">STYLEHUB</div>',
        unsafe_allow_html=True
    )

with nav2:
    st.markdown(
        '<div class="nav-item">HOME</div>',
        unsafe_allow_html=True
    )

with nav3:
    st.markdown(
        '<div class="nav-item">SHOP</div>',
        unsafe_allow_html=True
    )

with nav4:
    st.markdown(
        '<div class="nav-item">COLLECTION</div>',
        unsafe_allow_html=True
    )

with nav5:
    st.markdown(
        f'<div class="nav-item">🛒 {cart_count()}</div>',
        unsafe_allow_html=True
    )

with nav6:
    current_user = get_logged_in_user()
    first_name = html.escape(current_user["name"].split()[0])

    st.markdown(
        f'<div class="nav-item">Hi, {first_name}</div>',
        unsafe_allow_html=True
    )

with nav7:
    st.button("Logout", key="navbar_logout", on_click=handle_logout,
              use_container_width=True)

st.markdown("---")


# ================= CHECKOUT + PAYMENT + BILL PDF =================

def place_order():
    """Runs as a button callback (before the page reruns), so the cart count
    in the navbar updates immediately."""
    ss = st.session_state
    name = ss.get("co_name", "").strip()
    phone = ss.get("co_phone", "").strip()
    address = ss.get("co_address", "").strip()
    city = ss.get("co_city", "").strip()
    pin = ss.get("co_pin", "").strip()
    method = ss.get("co_payment", "UPI")

    if not name or not address or not city:
        ss.checkout_error = "Please fill your name, address and city."
        return
    if not (phone.isdigit() and len(phone) == 10):
        ss.checkout_error = "Please enter a valid 10-digit phone number."
        return
    if not (pin.isdigit() and len(pin) == 6):
        ss.checkout_error = "Please enter a valid 6-digit pincode."
        return
    if method == "UPI" and "@" not in ss.get("co_upi", ""):
        ss.checkout_error = "Please enter a valid UPI ID (example: name@upi)."
        return

    if ss.checkout_product == "cart":
        items = [dict(i) for i in ss.cart.values()]
    else:
        items = [{"product": ss.checkout_product, "quantity": 1}]
    if not items:
        ss.checkout_error = "Your cart is empty."
        return

    now = datetime.now()
    order = {
        "invoice_no": "SH-" + now.strftime("%Y%m%d-%H%M%S"),
        "date": now.strftime("%d %b %Y, %I:%M %p"),
        "customer": {
            "name": name, "phone": phone, "email": ss.get("co_email", "").strip(),
            "address": address, "city": city, "pincode": pin,
        },
        "payment_method": method,
        "payment_status": "PAY ON DELIVERY" if method == "Cash on Delivery" else "PAID",
        "items": items,
    }
    order["pdf"] = generate_invoice_pdf(order, base_dir=BASE_DIR)
    order["total"] = order_totals(items)[2]

    if ss.checkout_product == "cart":
        ss.cart = {}
    ss.order_done = order
    ss.checkout_error = ""


def close_checkout():
    st.session_state.checkout_product = None
    st.session_state.order_done = None
    st.session_state.checkout_error = ""


if st.session_state.checkout_product:

    st.markdown("---")
    st.markdown('<div class="section-title">CHECKOUT</div>', unsafe_allow_html=True)

    done = st.session_state.order_done

    if done:
        # ---------- order placed ----------
        st.success(
            f"🎉 Order placed! Thank you for shopping with StyleHub. "
            f"Invoice {done['invoice_no']} - total ₹{done['total']:,}"
        )
        st.download_button(
            "📄 Download Bill (PDF)",
            data=done["pdf"],
            file_name=f"StyleHub_Bill_{done['invoice_no']}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
        st.button("Continue Shopping", on_click=close_checkout, use_container_width=True)

    else:
        # ---------- order summary ----------
        checkout_item = st.session_state.checkout_product
        if checkout_item == "cart":
            items = list(st.session_state.cart.values())
        else:
            items = [{"product": checkout_item, "quantity": 1}]

        if not items:
            st.info("Your cart is empty.")
            st.button("Close", on_click=close_checkout)
        else:
            sub, disc, payable = order_totals(items)

            sum_col, form_col = st.columns([1, 1.3])

            with sum_col:
                st.markdown("#### Order Summary")
                for it in items:
                    p, q = it["product"], it["quantity"]
                    img = Path(p["image"])
                    if not img.is_absolute():
                        img = BASE_DIR / img
                    c1, c2 = st.columns([1, 2])
                    with c1:
                        if img.exists():
                            st.image(str(img), use_container_width=True)
                    with c2:
                        st.markdown(f"**{p['name']}**")
                        st.caption(f"Qty {q} | ₹{final_price(p)} each")
                st.divider()
                st.write(f"Subtotal: ₹{sub:,}")
                st.write(f"Discount: -₹{disc:,}")
                st.write("Delivery: FREE")
                st.markdown(f"### Total: ₹{payable:,}")

            with form_col:
                st.markdown("#### Delivery Details")
                if get_logged_in_user():
                    st.session_state.setdefault("co_name", get_logged_in_user()["name"])
                    st.session_state.setdefault("co_email", get_logged_in_user()["email"])
                st.text_input("Full name", key="co_name")
                a, b = st.columns(2)
                a.text_input("Phone (10 digits)", key="co_phone", max_chars=10)
                b.text_input("Email (optional)", key="co_email")
                st.text_area("Address", key="co_address", height=80)
                c, d = st.columns(2)
                c.text_input("City", key="co_city")
                d.text_input("Pincode", key="co_pin", max_chars=6)

                st.markdown("#### Payment")
                method = st.radio(
                    "Payment method",
                    ["UPI", "Card", "Cash on Delivery"],
                    key="co_payment", horizontal=True,
                    label_visibility="collapsed",
                )
                if method == "UPI":
                    st.text_input("UPI ID", placeholder="name@upi", key="co_upi")
                elif method == "Card":
                    st.caption("Demo mode: no card details are collected and no real money is charged.")
                else:
                    st.caption(f"Pay ₹{payable:,} in cash when your order arrives.")

                if st.session_state.checkout_error:
                    st.error(st.session_state.checkout_error)

                p1, p2 = st.columns([2, 1])
                with p1:
                    st.button(
                        f"Pay ₹{payable:,} & Place Order" if method != "Cash on Delivery"
                        else "Place Order",
                        on_click=place_order, use_container_width=True, type="primary",
                    )
                with p2:
                    st.button("Cancel", on_click=close_checkout, use_container_width=True)

            st.caption("Payment is simulated for this demo project; no real payment gateway is connected.")


# ================= HERO SECTION =================

hero_text, hero_image = st.columns([1.2, 1])

with hero_text:

    st.markdown(
        """
        <div class="hero">
            <div class="hero-title">
                LET'S EXPLORE<br>
                <span class="mark">YOUR STYLE.</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="hero-description">'
        'Discover pieces that match your personality.'
        '</div>'
        '<a class="shop-btn" href="#new-collection">SHOP NOW</a>',
        unsafe_allow_html=True
    )

with hero_image:

    hero_path = BASE_DIR / "Images/hero image for website.png"

    if hero_path.exists():

        st.image(
            str(hero_path),
            use_container_width=True
        )

    else:

        st.warning("Hero image not found.")


# ================= COLLECTION =================

st.markdown(
    '<div id="new-collection" class="section-title">'
    '<span class="mark">NEW</span> COLLECTION</div>',
    unsafe_allow_html=True
)

categories = ["All"] + sorted(
    set(product["category"] for product in products)
)

selected_category = st.selectbox(
    "Explore Categories",
    categories,
    label_visibility="collapsed"
)


# ================= FILTER PRODUCTS =================

if selected_category == "All":

    filtered_products = products

else:

    filtered_products = [
        product for product in products
        if product["category"] == selected_category
    ]


# ================= PRODUCT GRID =================

# one row = 3 products, so every card in a row starts at the same height
for row_start in range(0, len(filtered_products), 3):

    row_products = filtered_products[row_start:row_start + 3]
    row_cols = st.columns(3)

    for col, product in zip(row_cols, row_products):

        with col:

            if product.get("discount", 0):
                price_html = (
                    f'₹{final_price(product)} '
                    f'<span style="text-decoration:line-through;color:#999;font-weight:400">'
                    f'₹{product["price"]}</span> '
                    f'<span style="color:#d95f88;font-size:13px">{product["discount"]}% off</span>'
                )
            else:
                price_html = f'₹{product["price"]}'

            available_sizes = [
                size for size, quantity in product["sizes"].items()
                if quantity > 0
            ]
            sizes_text = ", ".join(available_sizes) if available_sizes else "Out of stock"

            st.markdown(
                product_image_html(product)
                + f'<div class="pcard-name">{html.escape(product["name"])}</div>'
                + f'<div class="pcard-price">{price_html}</div>'
                + f'<div class="pcard-info">Color: {html.escape(product["color"])} '
                + f'&nbsp;|&nbsp; Sizes: {sizes_text}</div>',
                unsafe_allow_html=True
            )

            button_col1, button_col2 = st.columns(2)

            with button_col1:

                if st.button(
                    "🛒 Add to Cart",
                    key=f"cart_{product['product_id']}",
                    use_container_width=True
                ):

                    add_to_cart(product)

                    st.toast("Added to cart!")

                    st.rerun()

            with button_col2:

                if st.button(
                    "Buy Now",
                    key=f"buy_{product['product_id']}",
                    use_container_width=True
                ):

                    st.session_state.checkout_product = product
                    st.session_state.order_done = None

                    st.rerun()

    st.write("")


# ================= CART =================

st.markdown("---")

st.markdown(
    '<div class="section-title">YOUR SHOPPING CART</div>',
    unsafe_allow_html=True
)

if st.session_state.cart:

    for product_id, item in list(st.session_state.cart.items()):

        product = item["product"]
        quantity = item["quantity"]

        cart_col1, cart_col2, cart_col3 = st.columns([2, 2, 1])

        with cart_col1:

            image_path = Path(product["image"])
            if not image_path.is_absolute():
                image_path = BASE_DIR / image_path

            if image_path.exists():

                st.image(
                    str(image_path),
                    width=180
                )

        with cart_col2:

            st.markdown(f"### {product['name']}")

            st.write(f"Color: {product['color']}")

            st.write(f"Price: ₹{final_price(product)}")

            st.write(f"Quantity: {quantity}")

            st.write(
                f"Subtotal: ₹{final_price(product) * quantity}"
            )

        with cart_col3:

            if st.button(
                "➖",
                key=f"minus_{product_id}"
            ):

                if quantity > 1:

                    st.session_state.cart[product_id]["quantity"] -= 1

                else:

                    del st.session_state.cart[product_id]

                st.rerun()

            if st.button(
                "➕",
                key=f"plus_{product_id}"
            ):

                st.session_state.cart[product_id]["quantity"] += 1

                st.rerun()

            if st.button(
                "🗑️ Remove",
                key=f"remove_{product_id}"
            ):

                del st.session_state.cart[product_id]

                st.rerun()

    st.markdown("---")

    st.markdown(
        f"### Total: ₹{cart_total()}"
    )

    if st.button("Proceed to Checkout", use_container_width=True):

        st.session_state.checkout_product = "cart"

        st.rerun()

else:

    st.info("Your cart is empty.")


# ================= FLOATING CHATBOT =================

st.markdown("""
<style>
/* Fixed floating launcher */
[data-testid="stPopover"] {
    position: fixed !important;
    right: 24px !important;
    bottom: 24px !important;
    z-index: 1000000 !important;
    width: 88px !important;
    height: 88px !important;
}

/* Navy circular launcher */
[data-testid="stPopover"] button {
    position: relative !important;
    width: 88px !important;
    height: 88px !important;
    min-width: 88px !important;
    min-height: 88px !important;
    padding: 0 !important;
    border: 0 !important;
    border-radius: 50% !important;
    background: #0B1F4D !important;
    color: transparent !important;
    overflow: hidden !important;
    box-shadow: 0 8px 28px rgba(11,31,77,.30) !important;
    animation: stylehub-float 3s ease-in-out infinite,
               stylehub-glow 3.2s ease-in-out infinite !important;
}

/* Hide Streamlit's button label */
[data-testid="stPopover"] button span,
[data-testid="stPopover"] button p,
[data-testid="stPopover"] button div {
    opacity: 0 !important;
    color: transparent !important;
}

/* Front-facing, centered white chatbot icon */
[data-testid="stPopover"] button::after {
    content: "" !important;
    position: absolute !important;
    inset: 0 !important;
    display: block !important;
    background-repeat: no-repeat !important;
    background-position: center center !important;
    background-size: 82% 82% !important;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Cpath d='M50 18V28' stroke='white' stroke-width='5' stroke-linecap='round'/%3E%3Ccircle cx='50' cy='13' r='6' fill='white'/%3E%3Cpath d='M29 28h42c14 0 23 10 23 23v9c0 14-10 23-23 23H56L39 94V83H29C15 83 6 73 6 60V51c0-13 9-23 23-23z' fill='white'/%3E%3Crect x='19' y='39' width='62' height='34' rx='17' fill='%230B1F4D'/%3E%3Ccircle cx='37' cy='56' r='6' fill='white'/%3E%3Ccircle cx='63' cy='56' r='6' fill='white'/%3E%3C/svg%3E") !important;
    z-index: 5 !important;
}

[data-testid="stPopover"] button:hover {
    background: #142D64 !important;
}

@keyframes stylehub-float {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-7px); }
}
@keyframes stylehub-glow {
    0%, 100% { box-shadow: 0 8px 26px rgba(11,31,77,.24); }
    50% { box-shadow: 0 12px 34px rgba(11,31,77,.42); }
}

[data-testid="stPopoverBody"] {
    width: 390px !important;
    max-width: calc(100vw - 28px) !important;
    max-height: 82vh !important;
    overflow-y: auto !important;
    border-radius: 24px !important;
    background: linear-gradient(145deg, #f7d6e1 0%, #edabc2 55%, #e581a1 100%) !important;
    padding: 18px !important;
    border: 1px solid rgba(255,255,255,0.6) !important;
    box-shadow: 0 12px 35px rgba(210, 90, 130, 0.25) !important;
}
/* Remove Streamlit's white/gray layers inside the popup */
[data-testid="stPopoverBody"] > div,
[data-testid="stPopoverBody"] [data-testid="stVerticalBlock"],
[data-testid="stPopoverBody"] [data-testid="stHorizontalBlock"],
[data-testid="stPopoverBody"] [data-testid="stMarkdownContainer"],
[data-testid="stPopoverBody"] [data-testid="stChatMessageContent"] {
    background: transparent !important;
}
[data-testid="stPopoverBody"] p,
[data-testid="stPopoverBody"] label,
[data-testid="stPopoverBody"] h3,
[data-testid="stPopoverBody"] h2,
[data-testid="stPopoverBody"] h1 {
    color: #54283a !important;
    overflow-wrap: anywhere !important;
}
[data-testid="stPopoverBody"] [data-testid="stChatMessage"] {
    background: rgba(255,255,255,0.48) !important;
    border-radius: 16px !important;
    border: 1px solid rgba(255,255,255,0.45) !important;
    padding: 10px !important;
}
/* Stronger readable typography */
[data-testid="stPopoverBody"] {
    font-family: Arial, Helvetica, sans-serif !important;
    font-weight: 600 !important;
}
[data-testid="stPopoverBody"] p,
[data-testid="stPopoverBody"] label,
[data-testid="stPopoverBody"] h1,
[data-testid="stPopoverBody"] h2,
[data-testid="stPopoverBody"] h3,
[data-testid="stPopoverBody"] [data-testid="stCaptionContainer"] {
    font-weight: 600 !important;
}

/* Distinct chat bubbles */
.stylehub-user-bubble {
    background: #d95f88 !important;
    color: #ffffff !important;
    padding: 13px 16px !important;
    margin: 10px 0 10px auto !important;
    border-radius: 18px 18px 5px 18px !important;
    max-width: 88% !important;
    font-weight: 700 !important;
    line-height: 1.55 !important;
    box-shadow: 0 3px 10px rgba(140,45,80,.15) !important;
}
.stylehub-ai-bubble {
    background: #fff7fb !important;
    color: #492337 !important;
    padding: 14px 16px !important;
    margin: 10px auto 10px 0 !important;
    border-radius: 18px 18px 18px 5px !important;
    max-width: 94% !important;
    font-weight: 600 !important;
    line-height: 1.6 !important;
    border: 1px solid rgba(255,255,255,.85) !important;
    box-shadow: 0 3px 10px rgba(140,45,80,.10) !important;
}
.stylehub-user-bubble * { color: #ffffff !important; font-weight: 700 !important; }
.stylehub-ai-bubble * { color: #492337 !important; font-weight: 600 !important; }

/* Send button: bold white text */
[data-testid="stPopoverBody"] [data-testid="stButton"] button,
[data-testid="stPopoverBody"] [data-testid="stFormSubmitButton"] button,
[data-testid="stPopoverBody"] [data-testid="stButton"] button p,
[data-testid="stPopoverBody"] [data-testid="stButton"] button span {
    background: #8f3456 !important;
    color: #ffffff !important;
    font-weight: 800 !important;
    font-size: 16px !important;
    border: none !important;
    border-radius: 12px !important;
}

[data-testid="stPopoverBody"] table {
    display: block !important;
    max-width: 100% !important;
    overflow-x: auto !important;
    white-space: normal !important;
}
[data-testid="stPopoverBody"] input,
[data-testid="stPopoverBody"] textarea {
    background: rgba(255,255,255,0.82) !important;
    color: #54283a !important;
    border: 1px solid #d96b8d !important;
    border-radius: 12px !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] button,
[data-testid="stPopoverBody"] [data-testid="stFormSubmitButton"] button {
    background: #8f3456 !important;
    color: white !important;
    border: none !important;
    border-radius: 12px !important;
}
[data-testid="stPopoverBody"] [data-testid="stButton"] button:hover,
[data-testid="stPopoverBody"] [data-testid="stFormSubmitButton"] button:hover {
    background: #742642 !important;
}
.chat-product-card {
    border: 1px solid rgba(255,255,255,.65);
    background: rgba(255,255,255,.55);
    border-radius: 15px;
    padding: 10px;
    margin: 8px 0;
}

@media (max-width: 600px) {
    [data-testid="stPopover"] {
        right: 16px !important;
        bottom: 16px !important;
    }
}
</style>
""", unsafe_allow_html=True)


# ================= CHAT HELPERS =================

def format_bubble(text):
    """Escape the text and turn **bold** + blank-line paragraphs into HTML,
    because markdown is not rendered inside a raw HTML <div>."""
    text = html.escape(str(text))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return "".join(f"<p style='margin:0 0 8px 0'>{p.replace(chr(10), '<br>')}</p>" for p in paragraphs)


def chat_add_to_cart(product):
    add_to_cart(product)
    st.toast(f"{product['name']} added to cart!")


def chat_buy_now(product):
    st.session_state.checkout_product = product
    st.session_state.order_done = None
    st.toast("Checkout opened - see the CHECKOUT section at the top of the page.")


def render_chat_product(p, key_prefix):
    image_path = Path(str(p.get("image", "")))
    if not image_path.is_absolute():
        image_path = BASE_DIR / image_path

    col_img, col_info = st.columns([1, 1.4])
    with col_img:
        st.markdown(product_image_html(p), unsafe_allow_html=True)
    with col_info:
        st.markdown(f"**{p.get('name', 'Product')}**")
        st.caption(f"Color: {p.get('color', '')} | {p.get('material', '')}")
        discount = p.get("discount", 0) or 0
        price = p.get("price", 0)
        if discount:
            st.markdown(f"**₹{price}**  ({discount}% off)")
        else:
            st.markdown(f"**₹{price}**")
        sizes = [s for s, q in p.get("sizes", {}).items() if q > 0]
        st.caption("Sizes: " + (", ".join(sizes) if sizes else "Out of stock"))

    pid = p.get("product_id", "")
    b1, b2 = st.columns(2)
    with b1:
        st.button("🛒 Add to Cart", key=f"{key_prefix}_cart_{pid}",
                  on_click=chat_add_to_cart, args=(p,), use_container_width=True)
    with b2:
        st.button("Buy Now", key=f"{key_prefix}_buy_{pid}",
                  on_click=chat_buy_now, args=(p,), use_container_width=True)
    st.divider()


with st.popover("💬", use_container_width=False):
    st.markdown("### ✨ StyleHub Assistant")
    st.caption("Ask about our clothing collection.")

    # Only the conversation history scrolls. The input/form is outside this area.
    with st.container(height=330, border=False):
        for msg_index, message in enumerate(st.session_state.messages):
            if message["role"] in ("user", "human"):
                st.markdown(
                    f'<div class="stylehub-user-bubble">{html.escape(message["content"])}</div>',
                    unsafe_allow_html=True
                )
            else:
                st.markdown(
                    f'<div class="stylehub-ai-bubble">{format_bubble(message["content"])}</div>',
                    unsafe_allow_html=True
                )
                if message.get("products"):
                    for p in message["products"]:
                        render_chat_product(p, key_prefix=f"chat{msg_index}")

    # Form prevents every keystroke from rerunning the whole page.
    with st.form(key="stylehub_chat_form", clear_on_submit=True):
        chat_question = st.text_input(
            "Your question",
            placeholder="Ask about colors, sizes or prices...",
            key="floating_chat_question"
        )
        submitted = st.form_submit_button("Send", use_container_width=True)

    if submitted and chat_question.strip():
        question = chat_question.strip()
        chat_id = st.session_state.chat_id

        if len(st.session_state.messages) == 0:
            db.update_chat_title(chat_id, question[:35])

        # Save human question to DB & session
        db.save_message(chat_id, "human", question)
        st.session_state.messages.append({"role": "human", "content": question})

        try:
            response = get_chat_response(
                question,
                history=st.session_state.messages[:-1]
            )
            if isinstance(response, dict):
                answer = response.get("answer", "I couldn't find an answer.")
                matched_products = response.get("products", [])
            else:
                answer = str(response)
                matched_products = []
        except Exception as e:
            answer = f"Sorry, something went wrong while answering: {e}"
            matched_products = []

        # Save ai response to DB & session
        db.save_message(chat_id, "ai", answer, matched_products)
        st.session_state.messages.append({
            "role": "ai",
            "content": answer,
            "products": matched_products
        })
        st.rerun()