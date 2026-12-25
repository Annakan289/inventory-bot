from io import BytesIO
import qrcode

def make_qr_png(deep_link: str) -> bytes:
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(deep_link)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
