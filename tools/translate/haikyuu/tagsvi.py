"""Japanese speaker tags and sound notes of Haikyu -> Vietnamese"""
import re,glob
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[3])
K={}
for r in '''あいうえお:a i u e o;かきくけこ:ka ki ku ke ko;さしすせそ:sa shi su se so;たちつてと:ta chi tsu te to;なにぬねの:na ni nu ne no;はひふへほ:ha hi fu he ho;まみむめも:ma mi mu me mo;やゆよ:ya yu yo;らりるれろ:ra ri ru re ro;わをん:wa o n;がぎぐげご:ga gi gu ge go;ざじずぜぞ:za ji zu ze zo;だぢづでど:da ji zu de do;ばびぶべぼ:ba bi bu be bo;ぱぴぷぺぽ:pa pi pu pe po'''.split(';'):
    a,b=r.split(':'); K.update(zip(a,b.split()))
def kana(s):
    s=''.join(chr(ord(c)-0x60) if 'ァ'<=c<='ヶ' else c for c in s); o='';i=0
    while i<len(s):
        c=s[i]
        if c in 'ゃゅょ':
            v={'ゃ':'a','ゅ':'u','ょ':'o'}[c]; o=o[:-1] if o.endswith('i') else o; o+=v if o.endswith(('sh','ch','j')) else 'y'+v
        elif c=='っ': i+=1; n=K.get(s[i],'') if i<len(s) else ''; o+=n[:1]+n
        elif c!='ー': o+=K.get(c,'')
        i+=1
    o=re.sub('ou','o',o); o=re.sub('oo','o',o); o=re.sub('uu','u',o)
    return o.capitalize()
G={}
FULL={}
for p in glob.glob(R+'/Phu-de/Nhat/Shirokuma-50-Haikyu-85-JA/Haikyu/*.srt'):
    for m in re.finditer(r'（([^（）()]+)[\(]([ぁ-んァ-ヶー ・　]+)[\)]',open(p,encoding='utf-8-sig').read()):
        if not re.search('[･・、]|.と[一-龥]|の.',m[1]): FULL.setdefault(re.sub('[ 　]','',m[1]),re.sub('[ 　]','',m[2]))
fam={k:v for k,v in FULL.items() if len(k)<=3}
for k,v in FULL.items():
    for f in sorted(fam,key=len,reverse=True):
        if k!=f and k.startswith(f) and v.startswith(fam[f]): G[k]=kana(fam[f])+' '+kana(v[len(fam[f]):]); break
    else: G[k]=kana(v)
for r in '''影山飛雄:Kageyama Tobio;清水潔子:Shimizu Kiyoko;西谷夕:Nishinoya Yu;田中冴子:Tanaka Saeko;木兎光太郎:Bokuto Kotaro;二口堅治:Futakuchi Kenji;宮侑:Miya Atsumu;宮治:Miya Osamu;赤木路成:Akagi Michinari;穴原孝昭:Anahara Takaaki;烏養一繋:Ukai Ikkei;鳥養一繋:Ukai Ikkei;烏養繋心:Ukai Keishin;鳥養繋心:Ukai Keishin;鳥養繁心:Ukai Keishin;雲雀田吹:Hibarida Fuki;福永招平:Fukunaga Shohei;黒川広樹:Kurokawa Hiroki;日向夏:Hinata Natsu;中島猛:Nakashima Takeru;中島勇:Nakashima Isamu;中島真:Nakashima Makoto;中島愛:Nakashima Ai;中島正義:Nakashima Masayoshi;谷地円:Yachi Madoka;小笠原大樹:Ogasawara Daiki;長松夢人:Nagamatsu Yumeto;滑津舞:Nametsu Mai;成田一仁:Narita Kazuhito;東峰旭:Azumane Asahi;月島明光:Tsukishima Akiteru;小学生の月島蛍:Tsukishima hồi tiểu học;狐爪:Kozume;孤爪:Kozume;黒尾:Kuroo;黒尾鉄朗:Kuroo Tetsuro;入畑伸照:Irihata Nobuteru;渡親治:Watari Shinji;溝口貞幸:Mizoguchi Sadayuki;山形隼人:Yamagata Hayato;小原豊:Obara Yutaka;斉藤明:Saito Akira;穴原:Anahara;鹿尾有敬:Shishio Arinori;孤爪研磨:Kozume Kenma;狐爪研磨:Kozume Kenma;緑下:Ennoshita;緑下力:Ennoshita Chikara;海:Kai;海信行:Kai Nobuyuki;北:Kita;北信介:Kita Shinsuke;森:Mori;大将:Daisho;大将優:Daisho Suguru;優:Yu;岩泉:Iwaizumi;岩泉一:Iwaizumi Hajime;侑:Atsumu;治:Osamu;鳥養:Ukai;繋心:Keishin;一繋:Ikkei;冴子:Saeko;二口:Futakuchi;明光:Akiteru;照島:Terushima;中島:Nakashima;渡:Watari;京谷:Kyotani;山形:Yamagata;百沢:Hyakuzawa;池尻:Ikejiri;十和田:Towada;古牧:Komaki;関向:Sekimukai;関向幸治:Sekimukai Koji;鎌先:Kamasaki;二岐:Futamata;南田:Minamida;円:Madoka;泉:Izumi;川渡:Kawatabi;入畑:Irihata;三咲:Misaki;小原:Obara;寺泊:Teradomari;銀島結:Ginjima Hitoshi;秋宮:Akimiya;沼尻:Numajiri;尾白アラン:Ojiro Aran;浅虫:Asamushi;横山:Yokoyama;松島:Matsushima;斉藤:Saito;溝口:Mizoguchi;小鹿野:Ogano;舞子:Maiko;姫川:Himekawa;姫川葵:Himekawa Aoi;山架美華:Yamaka Mika;駒木:Komaki;駒木輝:Komaki Hikaru;笹谷:Sasaya;ユウコ:Yuko;ハルカ:Haruka;アカネ:Akane;あかね:Akane;山本あかね:Yamamoto Akane;灰羽リエーフ:Haiba Lev;灰羽アリサ:Haiba Alisa;母畑:Bobata;土湯:Tsuchiyu;花山:Hanayama;鬼首:Onikobe;女川:Onagawa;大耳練:Omimi Ren;黒須法宗:Kurosu Norimune;福永:Fukunaga;作並:Sakunami;秋保:Akiu;川下:Kawashimo;角名倫太郎:Suna Rintaro;内沢:Uchizawa;芳賀:Haga;茶屋:Chaya;アヤ:Aya;玉山:Tamayama;昼神幸郎:Hirugami Sachiro;玉川:Tamagawa;タカ:Taka;白福:Shirofuku;彩:Aya;森岳:Moritake;稲垣:Inagaki;正義:Masayoshi;小田:Oda;長松:Nagamatsu;夏:Natsu;寺田:Terada;小作裕渡:Kosaku Yuto;山下アナ:Phát thanh viên Yamashita;桜井:Sakurai;菅野:Sugano;小野先生:Cô Ono;安藤:Ando;榎田:Enokida;大樹:Daiki;町子:Machiko;尾長:Onaga;強羅:Gora;宮ノ下:Miyanoshita;横手:Yokote;星野:Hoshino;東山:Higashiyama;勇:Isamu;鳴子:Naruko;あっちゃん:Acchan;寒河江勇将:Sagae Yusho;武田一徹:Takeda Ittetsu;貝掛亮文:Kaikake Ryobun;月岡千春:Tsukioka Chiharu;山崎良二:Yamazaki Ryoji;闇路建行:Yamiji Takeyuki;山代総司:Yamashiro Soji;白峰周:Shiramine Amane;輪島友和:Wajima Tomokazu;鹿尾有敬:Shishio Arinori;志賀智也:Shiga Tomoya;深谷謙朗:Fukatani Kenro;金沢伊織:Kanazawa Iori;和倉久彦:Wakura Hisahiko;手白球彦:Teshiro Tamahiko;理石平介:Riseki Heisuke;猛:Takeru;ツンツン:Tsuntsun;赤倉:Akakura;赤倉櫂:Akakura Kai;由良正太:Yura Shota;千石伸吾:Sengoku Shingo;白石優季:Shiraishi Yuki;白石優希:Shiraishi Yuki;雀田かおり:Suzumeda Kaori;小安颯真:Koyasu Soma;湯河浩二:Yugawa Koji;赤井沢:Akaizawa;奥岳:Okudake;犬畑昌彦:Inuhata Masahiko;研磨:Kenma;火焼:Hiyaki;火焼呼太郎:Hiyaki Kotaro;泉行高:Izumi Yukitaka;笹谷武仁:Sasaya Takehito;渋谷陸斗:Shibuya Rikuto;七沢健吾:Nanasawa Kengo;島府典明:Shimafu Noriaki;田沢裕樹:Tazawa Yuki;小笠原優:Ogasawara Yu;唐松拓巳:Karamatsu Takumi;吹上仁悟:Fukigami Shingo;飯坂信義:Iizaka Nobuyoshi;温川良明:Nurukawa Yoshiaki;鬼首正臣:Onikobe Masaomi;芦谷洋平:Ashiya Yohei;大滝真子:Otaki Mako;鷲尾辰生:Washio Tatsuki'''.split(';'):
    a,b=r.split(':'); G[a]=b
for r in '小野水穂:Ono;小野:Ono;高木:Takagi;ツルタ:Tsuruta;赤間:Akama;ナレーション:Lời dẫn;アリサ:Alisa;先島伊澄:Sakishima Isumi;先島:Sakishima;背黒晃彦:Seguro Akihiko;背黒:Seguro;広尾倖児:Hiroo Koji;広尾:Hiroo;潜尚保:Kuguri Naoyasu;戸美一同:Cả đội Nohebi;戸美応援団:Đội cổ vũ Nohebi;客:Khán giả'.split(';'): a,b=r.split(':'); G[a]=b
G['弧爪']='Kozume'; G['潔子']='Kiyoko'
for k,v in list(G.items()):                 # Izumiyukitaka -> Izumi Yukitaka
    if ' ' in v or len(k)<4: continue
    for f in sorted((f for f in G if len(f)<len(k) and k.startswith(f)),key=len,reverse=True):
        if v.lower().startswith(G[f].lower()): G[k]=G[f]+' '+v[len(G[f]):].capitalize(); break
SCH=dict(x.split(':') for x in '''青葉城西:Aoba Johsai;青城:Seijoh;白鳥沢:Shiratorizawa;烏野:Karasuno;烏:Karasuno;稲荷崎:Inarizaki;音駒:Nekoma;梟谷:Fukurodani;伊達工:Dateko;伊達工バレー部:Dateko;扇西:Ogiminami;扇南:Ohgiminami;生川:Ubugawa;角川:Kakugawa;角川学園:Kakugawa;和久谷南:Wakutani Minami;和久谷南一:Wakutani Minami;条善寺:Johzenji;森然:Shinzen;奥羽:Ou;常波:Tokonami;常波バレー部:Tokonami;椿原:Tsubakihara;白戸:Shirato;白戸女子:Shirato nữ;早流川:Sarukawa;栄和:Eiwa;英和:Eiwa;泉館:Izumidate;泉館中:Izumidate;泉石:Izumiishi;雨丸:Amemaru;鴎台:Kamomedai;玉山:Tamayama;北川第一:Kitagawa Daiichi;太白中:Taihaku;大岬:Omisaki;出羽一:Dewaichi;長虫:Nagamushi;豊黒:Toyokuro;筑井田高校:Tsukuida;野狐:Yako;他校:trường khác;両校:hai trường;烏野バレー部:Karasuno;白鳥沢バレー部:Shiratorizawa'''.split(';'))
ROLE=dict(x.split(':') for x in '''一同:Cả đội {};員:Đội viên {};員たち:Đội viên {};員一同:Cả đội {};の選手たち:Các cầu thủ {};選手たち:Các cầu thủ {};の選手:Cầu thủ {};選手:Cầu thủ {};の部員たち:Đội viên {};部員たち:Đội viên {};の部員:Đội viên {};部員:Đội viên {};部員一同:Cả đội {};の部員一同:Cả đội {};の生徒たち:Học sinh {};生徒たち:Học sinh {};の生徒:Học sinh {};生徒:Học sinh {};応援団:Đội cổ vũ {};の応援団:Đội cổ vũ {};応援団たち:Đội cổ vũ {};応援団員:Đội cổ vũ {};の監督:Huấn luyện viên {};監督:Huấn luyện viên {};のコーチ:Trợ lý {};コーチ:Trợ lý {};のキャプテン:Đội trưởng {};のＯＢ:Cựu học sinh {};控え選手:Cầu thủ dự bị {};控え一同:Dự bị {};リベロ:Libero {};メンバー:Đội {};男子:Nam sinh {};の女子たち:Nữ sinh {};２年:Năm hai {};１番:Số 1 {};８番:Số 8 {}'''.split(';'))
W=dict(x.split(':') for x in '''一同:Mọi người;男子生徒:Nam sinh;女子生徒:Nữ sinh;女性生徒:Nữ sinh;男子生徒たち:Các nam sinh;女子生徒たち:Các nữ sinh;３人:Ba người;２人:Hai người;４人:Bốn người;５人:Năm người;アナウンサー:Phát thanh viên;女性アナウンサー:Nữ phát thanh viên;部員たち:Các đội viên;部員:Đội viên;部員一同:Cả đội;選手:Cầu thủ;選手たち:Các cầu thủ;選手一同:Cả đội;観客:Khán giả;観客たち:Khán giả;男性:Người đàn ông;男性たち:Các ông;女性:Người phụ nữ;解説者:Bình luận viên;解説:Bình luận viên;応援団:Đội cổ vũ;応援団員:Đội cổ vũ;コーチ:Trợ lý huấn luyện viên;得点係:Người ghi điểm;生徒:Học sinh;生徒たち:Học sinh;生徒一同:Học sinh;教頭:Thầy hiệu phó;女子部員:Nữ đội viên;女子部員たち:Các nữ đội viên;教師:Giáo viên;先生:Giáo viên;アナウンス:Loa thông báo;場内アナウンス:Loa thông báo;男の子:Cậu bé;男の子たち:Các cậu bé;監督:Huấn luyện viên;部下:Cấp dưới;父親:Người bố;母親:Người mẹ;男:Người đàn ông;女:Người phụ nữ;女子たち:Các nữ sinh;男子たち:Các nam sinh;男子:Nam sinh;男子Ａ:Nam sinh A;男子Ｂ:Nam sinh B;男子Ｃ:Nam sinh C;主審:Trọng tài chính;副審:Trọng tài phụ;審判:Trọng tài;女子大生:Nữ sinh viên;大学生:Sinh viên;子供:Đứa trẻ;子ども:Đứa trẻ;子供たち:Bọn trẻ;記者:Phóng viên;女性記者:Nữ phóng viên;協会会長:Chủ tịch hiệp hội;店員:Nhân viên;大会委員:Ban tổ chức;大会委員長:Trưởng ban tổ chức;１年生:Học sinh năm nhất;１年生たち:Học sinh năm nhất;２年生:Học sinh năm hai;３年生:Học sinh năm ba;３年生一同:Học sinh năm ba;顧問:Thầy phụ trách;祖母:Bà;おばあちゃん:Bà;バスケ部員:Đội viên bóng rổ;バスケ部員たち:Đội viên bóng rổ;サッカー部員:Đội viên bóng đá;野球部員:Đội viên bóng chày;テニス部員:Đội viên tennis;陸上部員:Đội viên điền kinh;バレー部員たち:Đội viên bóng chuyền;先輩:Đàn anh;先輩部員:Đàn anh trong đội;用務員:Bác bảo vệ;校務員:Bác bảo vệ;おばちゃん:Bác gái;カラス:Quạ;鬼:Quỷ;謎の指導者:Người huấn luyện bí ẩn;コメンテーター:Bình luận viên;キャスター:Người dẫn chương trình;場内:Trong nhà thi đấu;会場内:Trong nhà thi đấu;試合会場:Nhà thi đấu;小学生たち:Học sinh tiểu học;街:Phố xá;店内:Trong quán'''.split(';'))
SFX=dict(x.split(':') for x in '''ホイッスル:Tiếng còi;笛の音:Tiếng còi;試合終了の笛の音:Tiếng còi kết thúc trận;試合終了のホイッスル:Tiếng còi kết thúc trận;試合終了の笛:Tiếng còi kết thúc trận;試合終了の合図:Tiếng còi kết thúc trận;セット終了の合図:Tiếng còi hết set;セット終了の笛:Tiếng còi hết set;セット終了の笛の音:Tiếng còi hết set;歓声:Tiếng reo hò;大歓声:Tiếng reo hò vang dội;ブザー:Tiếng chuông báo;ボールを打つ音:Tiếng đập bóng;ドアが開く音:Tiếng mở cửa;戸が開く音:Tiếng mở cửa;ドアが閉まる音:Tiếng đóng cửa;戸が閉まる音:Tiếng đóng cửa;引き戸が閉まる音:Tiếng đóng cửa;ドアが閉じる音:Tiếng đóng cửa;ドアの開閉音:Tiếng mở đóng cửa;戸の開閉音:Tiếng mở đóng cửa;ドアを開けようとする音:Tiếng cố mở cửa;吹奏楽の演奏:Dàn kèn chơi nhạc;チャイム:Tiếng chuông trường;終業のチャイム:Tiếng chuông tan học;和太鼓の演奏:Tiếng trống;太鼓の音:Tiếng trống;太鼓の演奏:Tiếng trống;太鼓の音と手拍子:Tiếng trống và vỗ tay;和太鼓と笛の演奏:Tiếng trống và sáo;笛の演奏:Tiếng sáo;楽器の演奏:Tiếng nhạc cụ;足音:Tiếng bước chân;走る足音:Tiếng chân chạy;駆け寄る足音:Tiếng chân chạy tới;駆けてくる足音:Tiếng chân chạy tới;集団の足音:Tiếng bước chân đông người;レシーブの音:Tiếng đỡ bóng;ボールが弾む音:Tiếng bóng nảy;ボールの落下音:Tiếng bóng rơi;ボールが落ちる音:Tiếng bóng rơi;ボールの音:Tiếng bóng;ボールが床を打つ音:Tiếng bóng đập sàn;ボールを上げる音:Tiếng chuyền bóng;トスの音:Tiếng chuyền bóng;拍手:Tiếng vỗ tay;手をたたく音:Tiếng vỗ tay;カラスの鳴き声:Tiếng quạ kêu;セミの鳴き声:Tiếng ve kêu;鳥の鳴き声:Tiếng chim hót;かもめの鳴き声:Tiếng hải âu kêu;ネコの鳴き声:Tiếng mèo kêu;犬の吠える声:Tiếng chó sủa;犬の鳴き声のアラーム音:Chuông báo tiếng chó sủa;操作音:Tiếng bấm phím;電話操作音:Tiếng bấm điện thoại;演奏が止まる:Tiếng nhạc dừng lại;荒い息遣い:Tiếng thở dốc;荒い息:Tiếng thở dốc;サーブの音:Tiếng giao bóng;おなかが鳴る音:Tiếng bụng réo;腹が鳴る音:Tiếng bụng réo;ブロックの音:Tiếng chắn bóng;スパイクの音:Tiếng đập bóng;せきばらい:Hắng giọng;シャッター音:Tiếng chụp ảnh;泣き声:Tiếng khóc;すすり泣き:Tiếng nức nở;深呼吸:Hít sâu;呼吸音:Tiếng thở;吐息:Tiếng thở ra;息を吸う音:Tiếng hít vào;息をのむ音:Tiếng nín thở;鼓動:Tiếng tim đập;音楽:Tiếng nhạc;動画の音楽:Tiếng nhạc trong video;携帯電話の着信音:Tiếng chuông điện thoại;電話の着信音:Tiếng chuông điện thoại;電話の呼び出し音:Tiếng chuông điện thoại;携帯電話の振動音:Tiếng điện thoại rung;携帯電話の通知音:Tiếng báo tin nhắn;携帯電話の発信音:Tiếng gọi điện;呼び出し音:Tiếng chuông chờ;メールの受信音:Tiếng báo tin nhắn;笑い声:Tiếng cười;握る音:Tiếng nắm chặt;つかむ音:Tiếng nắm lấy;手を握る音:Tiếng nắm tay;目覚まし時計の音:Tiếng đồng hồ báo thức;時計の針の音:Tiếng kim đồng hồ;くしゃみ:Hắt hơi;あくび:Ngáp;いびき:Tiếng ngáy;鼻歌:Ngân nga;歯ぎしり:Tiếng nghiến răng;車のエンジン音:Tiếng động cơ ô tô;どよめき:Tiếng xôn xao;手を合わせる音:Tiếng chắp tay;シューズの擦る音:Tiếng giày miết sàn;シューズの擦過音:Tiếng giày miết sàn;布を広げる音:Tiếng trải vải;缶が落ちる音:Tiếng lon rơi;メガホンを打ち合わせる音:Tiếng gõ loa tay;ゲームの音:Tiếng game;うがいの音:Tiếng súc miệng;頬をたたく音:Tiếng vỗ má;ほおをたたく音:Tiếng vỗ má;花瓶が割れる音:Tiếng bình hoa vỡ;テレビの音声:Tiếng ti vi;ドアチャイム:Tiếng chuông cửa;スイカを食べる音:Tiếng ăn dưa hấu;聞き取れない言葉:Nói không nghe rõ;衝撃音:Tiếng va mạnh;衝突音:Tiếng va chạm;足を殴る音:Tiếng đấm vào chân;蛇口を閉める音:Tiếng khóa vòi nước;沸騰する音:Tiếng nước sôi;モップがけの音:Tiếng lau sàn;吹き出し笑い:Phì cười;本坪鈴が鳴る音:Tiếng chuông đền;自動販売機のボタンを押す音:Tiếng bấm máy bán hàng;風呂おけを置く音:Tiếng đặt chậu tắm;湯から上がる音:Tiếng bước ra khỏi bồn;水が流れる音:Tiếng nước chảy;ハードルが倒れる音:Tiếng rào chắn đổ;つばを飲み込む音:Tiếng nuốt nước bọt;２人の唾を飲み込む音:Tiếng hai người nuốt nước bọt;エコー:Tiếng vang;着地音:Tiếng tiếp đất;ファスナーの音:Tiếng kéo khóa;やすりをかける音:Tiếng giũa móng;うなり声:Tiếng gầm gừ;シャワーが出る音:Tiếng vòi sen;コップを置く音:Tiếng đặt cốc;すする音:Tiếng húp;場内アナウンスの声:Loa thông báo;鼻づまりの声:Giọng nghẹt mũi;街のけん騒:Tiếng phố xá ồn ào;店内の喧騒:Tiếng ồn trong quán;場内のけん騒:Tiếng ồn trong nhà thi đấu'''.split(';'))
SUF=[x.split(':') for x in '''の荒い息とせき込み:Tiếng {} thở dốc và ho;の荒い息遣い:Tiếng {} thở dốc;の荒い息:Tiếng {} thở dốc;の拍手と歓声:Tiếng {} vỗ tay reo hò;の歓声:Tiếng {} reo hò;の笑い声:Tiếng {} cười;のあくび:{} ngáp;のいびき:Tiếng {} ngáy;のくしゃみ:{} hắt hơi;の泣き声:Tiếng {} khóc;のすすり泣き:Tiếng {} nức nở;のため息:{} thở dài;の鼻歌:{} ngân nga;の口笛:{} huýt sáo;のどよめき:Tiếng {} xôn xao;のざわめき:Tiếng {} xôn xao;の声援:Tiếng {} cổ vũ;の拍手:Tiếng {} vỗ tay;の掛け声:Tiếng {} hô;の足音:Tiếng bước chân của {};のせきばらい:{} hắng giọng;の歯ぎしり:{} nghiến răng;の寝息:Tiếng {} thở khi ngủ;の深呼吸:{} hít sâu;の呼吸音:Tiếng {} thở;の吐息:{} thở ra;の話し声:Tiếng {} trò chuyện;の騒ぎ声:Tiếng {} ồn ào;のにぎやかな声:Tiếng {} rôm rả;のもめる声:Tiếng {} cãi nhau;の力む声:Tiếng {} gồng sức;のブーイング:Tiếng {} la ó;の声:Tiếng {}'''.split(';')]
def low(s): return s[0].lower()+s[1:] if s.split()[0] in ('Các','Cả','Đội','Mọi','Hai','Ba','Bốn','Năm','Khán','Học','Nam','Nữ','Cậu','Bọn','Phát','Bình','Đàn','Người','Trong','Nhà') else s
def name(n):
    n=re.sub('[ 　]','',n)
    if n in W: return W[n]
    if n in G: return G[n]
    m=re.match('(小学生|中学生|高校生|幼い)の?(.+)$',n)
    if m and name(m[2]): return name(m[2])+' '+{'小学生':'hồi tiểu học','中学生':'hồi cấp hai','高校生':'hồi cấp ba','幼い':'hồi nhỏ'}[m[1]]
    for a in sorted(SCH,key=len,reverse=True):
        if n.startswith(a):
            r=re.sub('[１２]$','',n[len(a):])
            if not r: return SCH[a]
            if r in ROLE: return ROLE[r].format(SCH[a])
    for s,v in (('の母','Mẹ {}'),('の祖母','Bà {}'),('の祖父','Ông {}'),('メンバー','Đội {}'),('たち','{} và các bạn')):
        if n.endswith(s) and name(n[:-len(s)]): return v.format(name(n[:-len(s)]))
    if n in ('烏野と条善寺の選手たち','烏野と生川の部員たち'): return 'Hai đội'
    parts=[p for p in re.split('[･・、]|と(?=[一-龥ァ-ヶ生])',n) if p]
    if len(parts)>1:
        v=[name(p) for p in parts]
        if all(v): return ', '.join(v)
def tag(n):
    """inside of （ ）-> Vietnamese, or None"""
    n=n.strip()
    if n=='応援団の声援': return 'Tiếng cổ vũ'
    if n in SFX: return SFX[n]
    v=name(n)
    if v: return v
    for s,f in SUF:
        if n.endswith(s):
            v=name(n[:-len(s)])
            if v: 
                r=f.format(low(v)); return r[0].upper()+r[1:]
def interj(t):
    """a line that is only a cry or a breath -> Vietnamese, or None"""
    x=re.sub('[ 　]','',t)
    n=''
    if re.search('[一-龥０-９A-Za-z♪]',x): return None
    c=re.sub('[っッーｰ～〜…—―！？!?。、]','',x)
    c=''.join(chr(ord(a)-0x60) if 'ァ'<=a<='ン' else a for a in c)
    e='?' if '？' in x else '!' if '！' in x else '...' if '…' in x else '.'
    T=[('はあ$','Hả?' if '？' in x else 'Hộc'+e),('(はあ){2,}','Hộc hộc...'),('ああ+','Aaa'+e if e!='.' else 'Aa...'),('あ','A'+e if e!='?' else 'Hả?'),('うん',('Hử?' if '？' in x else 'Ừm...' if '…' in x or 'ー' in x else 'Ừ.')),
       ('ん+|むむ*|ぬ+',('Hử?' if '？' in x else 'Hừm...' if e=='...' else 'Hự'+e)),('う+|ぐ+|くう*|くく*|ぎ+|ぬぐ',('Hử?' if '？' in x else 'Hự'+e)),('え+',('Hả?' if e in '?.' else 'Hả'+e)),('お+','Ồ'+e),('ふ|へ',('Hả?' if '？' in x else 'Hừ'+e)),
       ('ふう+|ふぅ+','Phù...'),('ふふ+|へへ+|えへへ*|ひひ*|うふふ*|にひひ*|いひひ*','Hì hì.'),('(はは)+は*|あはは+|わはは+|ふは+|ふっ?はは*は*|なはは+|がはは+','Ha ha ha!'),('は',('Hả?' if '？' in x else 'Hả!' if '！' in x else 'A...')),('ち|ちぇ','Chậc!'),('す+う*|すう+','(Hít vào)'),('い+|いて+|いで+','Ối!'),('が|げ|げえ','Ặc!'),('ない[すさ]あ?|ないさあ+','Giao bóng tốt!'),('ないすれしいぶ','Đỡ bóng tốt!'),('ないすきい','Đập tốt lắm!'),('ないすとす','Chuyền tốt!'),('どんまい+','Không sao!'),('そうれ|そおれ','Hây!'),
       ('うわ+あ*|わ+あ*|うあ+|うああ+|ぎゃ+あ*|どわ+|おわ+|ひ+い*|ひい+','Oaaa'+(e if e!='.' else '!')),('うお+|おおお+|うおお+|だあ+|おら+あ*|おりゃ+あ*|うら+あ*|よいしょ|おお','Uooo!'),('ふん','Hừ!'),('ふうん+|ふん','Hừm.'),('はい','Vâng.'),('いえ|いいえ','Không ạ.'),('そおれ|それ','Hây!'),('うええい|うえい|えい|ほい|おい','Hây!'),('あざす','Cảm ơn ạ!'),('おうらい|おらい','Để tôi!'),('な','Cái...!'),('しゃあ+|しゃ|よしゃ+あ*|よし|よ','Được rồi!'),('ごほ+|げほ+|けほ+|(ごほ){2,}|(げほ){2,}|(けほ){2,}','Khụ khụ!')]
    for p,v in T:
        if re.fullmatch(p,c): return v
    toks=[w for w in re.split('[ 　…!！?？]+',t.strip()) if w]
    if len(toks)>1:
        v=[interj(w) for w in toks]
        if all(v):
            u=[a.rstrip('.!') for a in dict.fromkeys(v)][:2]; return ', '.join([u[0]]+[a.lower() for a in u[1:]])+(e if e!='.' else '...')
    m=re.fullmatch('(はあ|ふう)+',c)
    if m: return 'Hộc hộc...'
    if re.fullmatch('[あいうえおんはひふへほくぐわぎがやかゃぁぃぅぇぉ]+',c) and len(c)<12: return 'Hự'+e
    return None
if __name__=='__main__':
    bad=[]
    for f in ('names.txt','sfx.txt'):
        for l in open(f):
            n=l.split('\t')[0]
            if not tag(n): bad.append(n)
    print(len(bad),bad)
    import random; random.seed(3); a=[l.split('\t')[0] for l in open('names.txt')][:260]+[l.split('\t')[0] for l in open('sfx.txt') if 'の' in l]
    print(' | '.join(f'{n}={tag(n)}' for n in a if n in G or 'の' in n or '･' in n)[:7500])
