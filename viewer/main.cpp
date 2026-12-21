#include <QApplication>
#include <QCommandLineParser>
#include <QDir>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMouseEvent>
#include <QPainter>
#include <QWidget>
#include <cmath>

class Pager : public QWidget {
    const QStringList pins = {"BTN_LEFT", "BTN_MID", "BTN_RIGHT", "BTN_SPK"};
    const QStringList labels = {"PREV", "OK", "NEXT", "SOUND", "POWER"};
    const QStringList messages = {"Meet at the pier.", "Signal received!", "Home by sunset."};
    const QRect keys[5] = {{-202,62,112,48}, {-56,62,112,48}, {90,62,112,48},
                           {48,-119,74,27}, {132,-119,70,27}};
    QSet<QString> failed;
    QTransform face;
    QPointF origin;
    double yaw = -.32, pitch = .20;
    int page = 0, pressed = -1;
    bool power = true, sound = true, dragging = false;
    QSet<int> read;

    bool enabled(int k) const {
        return k == 4 || (power && !failed.contains(pins[k]));
    }
    void activate(int k) {
        if (!enabled(k)) return;
        switch (k) {
        case 0: page = (page + messages.size()-1) % messages.size(); break;
        case 1: read.insert(page); break;
        case 2: page = (page+1) % messages.size(); break;
        case 3: sound = !sound; break;
        case 4: power = !power; break;
        }
        if (power && sound && enabled(3) && isVisible()) QApplication::beep();
        update();
    }
    int hit(QPointF pos) const {
        QPointF local = face.inverted().map(pos);
        for (int i=0; i<5; ++i)
            if (keys[i].contains(local.toPoint()) && enabled(i)) return i;
        return -1;
    }
    void mousePressEvent(QMouseEvent *e) override {
        origin = e->position();
        dragging = false;
        pressed = hit(origin);
        update();
    }
    void mouseMoveEvent(QMouseEvent *e) override {
        auto delta = e->position()-origin;
        if (!dragging && delta.manhattanLength()<5) return;
        dragging = true;
        pressed = -1;
        yaw = qBound(-1.35, yaw + delta.x()*.008, 1.35);
        pitch = qBound(-1., pitch - delta.y()*.008, 1.);
        origin = e->position();
        update();
    }
    void mouseReleaseEvent(QMouseEvent *e) override {
        if (pressed>=0 && pressed==hit(e->position())) activate(pressed);
        pressed = -1;
        update();
    }
    void paintEvent(QPaintEvent *) override {
        QPainter p(this);
        draw(p);
    }
    void draw(QPainter &p) {
        p.setRenderHint(QPainter::Antialiasing);
        p.fillRect(rect(), QColor("#101726"));
        p.translate(width()/2., height()/2.);
        double scale = qMin(width()/800.,height()/500.);
        p.scale(scale,scale);
        auto text = [&](QRect r, QString s, int size, QColor c) {
            QFont f("monospace"); f.setPixelSize(size); f.setBold(true);
            p.setFont(f); p.setPen(c); p.drawText(r, Qt::AlignCenter, s);
        };
        auto box = [&](QRect r, int radius, QBrush brush) {
            p.setPen(Qt::NoPen); p.setBrush(brush); p.drawRoundedRect(r,radius,radius);
        };
        QColor mint("#69f4cd"), ink("#152836"), muted("#8ea5ba");
        text({-380,-232,760,30},"M I O L A B    /    POCKET RECEIVER",15,mint);
        text({-380,197,760,24},"Drag to rotate   /   Click a key   /   OK marks read",14,muted);
        if (!failed.empty()) text({-400,220,800,24},"Disabled: " + QStringList(failed.values()).join(" "),12,QColor("#ffa377"));
        p.setPen(Qt::NoPen); p.setBrush(QColor("#090e19")); p.drawEllipse(QRect(-230,145,460,34));
        const auto view = p.worldTransform();
        // Orthographic projection of rounded cross sections, rear to front.
        for (int z=-32; z<=32; ++z) {
            QTransform layer(cos(yaw),sin(yaw)*sin(pitch),0,cos(pitch),
                             z*sin(yaw),-z*cos(yaw)*sin(pitch));
            p.setWorldTransform(layer*view);
            int bevel = qMax(0,abs(z)-24);
            box(QRect(-242,-142,484,284).adjusted(bevel,bevel,-bevel,-bevel),42,
                abs(z)<3 ? ink : QColor("#536678").lighter(85+z));
        }
        face = p.worldTransform();
        QLinearGradient shell(-220,-130,180,140);
        shell.setColorAt(0,QColor("#435970")); shell.setColorAt(1,QColor("#202d40"));
        box({-233,-133,466,266},39,shell);
        text({-210,-119,130,27},"MIO  /  03",18,Qt::white);
        box({-207,-83,414,131},19,QColor("#101925"));
        bool lcd = power && !failed.contains("LCD_CS") && !failed.contains("LCD_CLK") && !failed.contains("LCD_MOSI");
        bool lit = power && !failed.contains("LCD_BACKLIGHT");
        box({-196,-72,392,109},10,lit ? QColor("#b9efbf") : QColor("#63776e"));
        if (lcd) {
            text({-185,-64,370,25},QString("INBOX   0%1 / 03       %2").arg(page+1).arg(read.contains(page)?"READ":"NEW"),16,ink);
            box({-172,-36,344,2},1,ink);
            text({-192,-32,384,63},messages[page],29,ink);
        }
        for (int i=0; i<5; ++i) {
            QRect r = keys[i];
            box(r.translated(0,4),13,ink);
            if (pressed==i) r.translate(0,4);
            QColor cap = i==1 ? mint : i==4 ? QColor("#ff976e") : QColor("#dae6ee");
            box(r,13,enabled(i)?cap:muted);
            QString label = i==3 && !sound ? "MUTED" : labels[i];
            if (i<4 && failed.contains(pins[i])) label = "X "+labels[i];
            text(r,label,i<3?18:12,ink);
        }
    }
public:
    bool loadReport(QString path) {
        QFile f(path);
        if (!f.open(QIODevice::ReadOnly)) return false;
        auto checks = QJsonDocument::fromJson(f.readAll()).object().value("checks");
        if (!checks.isArray()) return false;
        for (auto v : checks.toArray()) {
            auto c = v.toObject();
            QString pin = c.value("macro").toString();
            if (pin.isEmpty() || !c.value("ok").isBool()) return false;
            if (!c.value("ok").toBool() || c.value("expected")!=c.value("actual")) failed.insert(pin);
        }
        return true;
    }
    bool record(QDir dir) {
        if (!dir.mkpath(".")) return false;
        const int sequence[] = {2,1,2,0,3,4,4,0,1,2};
        for (int n=0; n<100; ++n) {
            yaw = -.56*cos(n*.063); pitch = .16*sin(n*.126);
            int k = sequence[n/10];
            pressed = n%10>=5 && n%10<8 && enabled(k) ? k : -1;
            if (n%10==8) activate(k);
            QImage image(size(),QImage::Format_RGB32);
            QPainter p(&image); draw(p); p.end();
            if (!image.save(dir.filePath(QString("%1.png").arg(n,4,10,QChar('0'))))) return false;
        }
        return true;
    }
};

int main(int argc,char **argv) {
    QApplication app(argc,argv);
    QCommandLineParser cli;
    cli.addHelpOption();
    cli.addOption({"record","Save 100 PNG frames at 10 fps","DIR"});
    cli.addPositionalArgument("report","JSON checks","[report]");
    cli.process(app);
    Pager pager;
    pager.resize(800,500);
    pager.setWindowTitle("MioLab | Pager");
    auto args = cli.positionalArguments();
    if (args.size()>1 || (!args.empty() && !pager.loadReport(args.first()))) {
        qCritical("Expected one optional readable JSON checks report"); return 1;
    }
    if (cli.isSet("record")) {
        if (pager.record(QDir(cli.value("record")))) return 0;
        qCritical("Cannot write frames"); return 1;
    }
    pager.show();
    return app.exec();
}
