"""norm(text): one spelling for names and terms of the ready-made Vietnamese subtitles"""
import re
RULES=[(r'Shouyou','Shoyo'),(r'Kouji','Koji'),(r'Yuu\b','Yu'),(r'Tooru','Toru'),(r'Kuroo\b','Kuroo'),(r'Seij(ou|oh|o)\b','Aoba Josai'),(r'Johsai','Josai'),(r'Đại [đĐ]ế Vương','Đại Vương'),(r'[Tt]rường [Cc]ao trung','trường cấp ba'),(r'[Cc]ao trung','cấp ba'),
 (r'Xin được chỉ giáo( ạ)?','Mong được giúp đỡ ạ'),(r'Tiếp theo trong Haikyu!!?','Tập sau của Haikyu!!:'),(r'Tiếp theo trên Haikyu!!?','Tập sau của Haikyu!!:'),
 (r'\b([Hh])ồi trung học\b',r'\1ồi cấp hai'),(r'học sinh trung học','học sinh cấp hai'),(r'tr[ưu]ờng trung học','trường cấp hai'),
 (r'[Vv]ị thần bảo hộ|Vệ Binh','Thần hộ mệnh'),(r'Người khổng lồ tí hon',lambda m:'người khổng lồ tí hon' if m.start() else m[0]),(r'\bÁt [Cc]hủ [Bb]ài\b','Ace'),
 (r'[Gg]iải Liên trường','Inter-High'),(r'Liên trường','Inter-High'),(r'\btường chắn\b','hàng chắn'),(r'Bóng tự do','Bóng ngon'),(r'bóng tự do','bóng ngon'),
 (r'\bÊ\b','Này'),(r'\.\.\.\.+','...'),(r' +([,.!?])(?!\.)',r'\1'),(r',(?=[^\W\d])',', ')]
def norm(t):
    for a,b in RULES: t=re.sub(a,b,t)
    return t
