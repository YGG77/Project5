from flask import Flask, render_template, redirect, url_for, flash, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-key-12345'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///travel_diary.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# Модели
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True)
    email = db.Column(db.String(120), unique=True)
    password_hash = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Отношение с TravelEntry
    travel_entries = db.relationship('TravelEntry', backref='user_ref', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class TravelEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    description = db.Column(db.Text)
    location = db.Column(db.String(200))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    image_filename = db.Column(db.String(300))
    travel_cost = db.Column(db.Float)
    heritage_sites = db.Column(db.Text)
    places_to_visit = db.Column(db.Text)
    mobility_rating = db.Column(db.Integer)
    safety_rating = db.Column(db.Integer)
    popularity_rating = db.Column(db.Integer)
    greenery_rating = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Маршруты
@app.route('/')
def index():
    """Главная страница"""
    try:
        from sqlalchemy.orm import joinedload
        entries = TravelEntry.query.options(joinedload(TravelEntry.user_ref)) \
            .order_by(TravelEntry.created_at.desc()).limit(6).all()
    except:
        entries = []

    return render_template('index.html', entries=entries)


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Регистрация"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')

        if not username or not email or not password:
            flash('Все поля обязательны для заполнения', 'danger')
            return redirect(url_for('register'))

        if len(password) < 6:
            flash('Пароль должен содержать минимум 6 символов', 'danger')
            return redirect(url_for('register'))

        # Проверяем, существует ли пользователь
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Пользователь с таким email уже существует', 'danger')
            return redirect(url_for('register'))

        # Создаем нового пользователя
        user = User(username=username, email=email)
        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash('Регистрация успешна! Теперь вы можете войти.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Авторизация"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        user = User.query.filter_by(email=email).first()

        if user and user.check_password(password):
            login_user(user, remember=True)
            flash(f'Добро пожаловать, {user.username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Неверный email или пароль', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """Выход"""
    logout_user()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard():
    """Личный кабинет"""
    user_entries = TravelEntry.query.filter_by(user_id=current_user.id) \
        .order_by(TravelEntry.created_at.desc()).all()
    return render_template('dashboard.html', entries=user_entries)


@app.route('/create_entry', methods=['GET', 'POST'])
@login_required
def create_entry():
    """Создание записи"""
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        location = request.form.get('location')

        if not title or not description or not location:
            flash('Заполните обязательные поля', 'danger')
            return redirect(url_for('create_entry'))

        # Создаем запись
        entry = TravelEntry(
            title=title,
            description=description,
            location=location,
            latitude=float(request.form.get('latitude')) if request.form.get('latitude') else None,
            longitude=float(request.form.get('longitude')) if request.form.get('longitude') else None,
            travel_cost=float(request.form.get('travel_cost')) if request.form.get('travel_cost') else None,
            mobility_rating=int(request.form.get('mobility_rating')) if request.form.get('mobility_rating') else None,
            safety_rating=int(request.form.get('safety_rating')) if request.form.get('safety_rating') else None,
            popularity_rating=int(request.form.get('popularity_rating')) if request.form.get(
                'popularity_rating') else None,
            greenery_rating=int(request.form.get('greenery_rating')) if request.form.get('greenery_rating') else None,
            user_id=current_user.id
        )

        # Обработка списков
        heritage_sites = request.form.get('heritage_sites', '')
        if heritage_sites:
            sites = [site.strip() for site in heritage_sites.split(',') if site.strip()]
            entry.heritage_sites = json.dumps(sites, ensure_ascii=False)

        places_to_visit = request.form.get('places_to_visit', '')
        if places_to_visit:
            places = [place.strip() for place in places_to_visit.split(',') if place.strip()]
            entry.places_to_visit = json.dumps(places, ensure_ascii=False)

        # Обработка изображения
        if 'image' in request.files:
            image = request.files['image']
            if image and image.filename:
                filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{image.filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                image.save(filepath)
                entry.image_filename = filename

        db.session.add(entry)
        db.session.commit()

        flash('Запись успешно создана!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('create_entry.html')


@app.route('/entries')
def view_entries():
    """Все записи"""
    try:
        from sqlalchemy.orm import joinedload
        page = request.args.get('page', 1, type=int)
        entries = TravelEntry.query.options(joinedload(TravelEntry.user_ref)) \
            .order_by(TravelEntry.created_at.desc()).paginate(
            page=page, per_page=9, error_out=False)
    except:
        entries = []

    return render_template('view_entries.html', entries=entries)


@app.route('/entry/<int:entry_id>')
def entry_detail(entry_id):
    """Детали записи"""
    try:
        from sqlalchemy.orm import joinedload
        entry = TravelEntry.query.options(joinedload(TravelEntry.user_ref)).get_or_404(entry_id)
    except:
        flash('Запись не найдена', 'danger')
        return redirect(url_for('view_entries'))

    # Парсинг JSON
    heritage_sites = []
    if entry.heritage_sites:
        try:
            heritage_sites = json.loads(entry.heritage_sites)
        except:
            pass

    places_to_visit = []
    if entry.places_to_visit:
        try:
            places_to_visit = json.loads(entry.places_to_visit)
        except:
            pass

    return render_template('entry_detail.html',
                           entry=entry,
                           heritage_sites=heritage_sites,
                           places_to_visit=places_to_visit)


@app.route('/profile/<username>')
def user_profile(username):
    """Профиль пользователя"""
    user = User.query.filter_by(username=username).first_or_404()
    entries = TravelEntry.query.filter_by(user_id=user.id) \
        .order_by(TravelEntry.created_at.desc()).all()
    return render_template('user_profile.html', user=user, entries=entries)


def init_database():
    """Инициализация базы данных с тестовыми данными"""
    with app.app_context():
        # Очищаем базу данных
        db.drop_all()
        db.create_all()

        print("🔄 Создание тестовых данных...")

        # Создаем тестовых пользователей
        users_data = [
            {"username": "Путешественник", "email": "test@example.com", "password": "password123"},
            {"username": "Анна_Иванова", "email": "anna@example.com", "password": "anna123"},
            {"username": "Максим_Петров", "email": "maxim@example.com", "password": "maxim123"}
        ]

        users = []
        for user_data in users_data:
            user = User(username=user_data["username"], email=user_data["email"])
            user.set_password(user_data["password"])
            users.append(user)
            db.session.add(user)

        db.session.commit()

        # Создаем тестовые записи
        travel_entries = [
            {
                "title": "Романтический Париж",
                "description": "Незабываемое путешествие в город любви. Посетил Эйфелеву башню, Лувр и прогулялся по набережной Сены.",
                "location": "Париж, Франция",
                "latitude": 48.8566,
                "longitude": 2.3522,
                "travel_cost": 2500.00,
                "heritage_sites": ["Эйфелева башня", "Лувр", "Собор Парижской Богоматери"],
                "places_to_visit": ["Монмартр", "Елисейские поля", "Латинский квартал"],
                "mobility_rating": 5,
                "safety_rating": 4,
                "popularity_rating": 5,
                "greenery_rating": 3,
                "user_id": users[0].id
            },
            {
                "title": "Загадочный Египет",
                "description": "Путешествие к пирамидам Гизы. Невероятные впечатления от древних сооружений.",
                "location": "Каир, Египет",
                "latitude": 30.0444,
                "longitude": 31.2357,
                "travel_cost": 1800.50,
                "heritage_sites": ["Пирамиды Гизы", "Великий Сфинкс", "Каирский музей"],
                "places_to_visit": ["Нил", "Хан эль-Халили", "Цитадель"],
                "mobility_rating": 3,
                "safety_rating": 3,
                "popularity_rating": 4,
                "greenery_rating": 2,
                "user_id": users[0].id
            },
            {
                "title": "Сказочная Прага",
                "description": "Красивый город с удивительной архитектурой. Особенно понравился Пражский град.",
                "location": "Прага, Чехия",
                "latitude": 50.0755,
                "longitude": 14.4378,
                "travel_cost": 1200.75,
                "heritage_sites": ["Пражский град", "Карлов мост", "Астрономические часы"],
                "places_to_visit": ["Староместская площадь", "Вышеград", "Петршин холм"],
                "mobility_rating": 4,
                "safety_rating": 5,
                "popularity_rating": 4,
                "greenery_rating": 4,
                "user_id": users[1].id
            },
            {
                "title": "Экзотический Тайланд",
                "description": "Теплое море и белоснежные пляжи. Отличное место для отдыха и дайвинга.",
                "location": "Пхукет, Таиланд",
                "latitude": 7.8804,
                "longitude": 98.3923,
                "travel_cost": 1500.25,
                "heritage_sites": ["Храм Большого Будды", "Старый город Пхукет"],
                "places_to_visit": ["Пляж Патонг", "Острова Пхи-Пхи", "Ночной рынок"],
                "mobility_rating": 4,
                "safety_rating": 4,
                "popularity_rating": 5,
                "greenery_rating": 5,
                "user_id": users[2].id
            }
        ]

        for entry_data in travel_entries:
            entry = TravelEntry(
                title=entry_data["title"],
                description=entry_data["description"],
                location=entry_data["location"],
                latitude=entry_data["latitude"],
                longitude=entry_data["longitude"],
                travel_cost=entry_data["travel_cost"],
                heritage_sites=json.dumps(entry_data["heritage_sites"], ensure_ascii=False),
                places_to_visit=json.dumps(entry_data["places_to_visit"], ensure_ascii=False),
                mobility_rating=entry_data["mobility_rating"],
                safety_rating=entry_data["safety_rating"],
                popularity_rating=entry_data["popularity_rating"],
                greenery_rating=entry_data["greenery_rating"],
                user_id=entry_data["user_id"]
            )
            db.session.add(entry)

        db.session.commit()
        print("✅ Тестовые данные созданы!")


if __name__ == '__main__':
    # Создаем папку для загрузок
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Инициализируем базу данных
    init_database()

    print("\n" + "=" * 60)
    print("🚀 ДНЕВНИК ПУТЕШЕСТВИЙ ЗАПУЩЕН")
    print("=" * 60)
    print("\n📋 Тестовые учетные записи:")
    print("1. Email: test@example.com | Пароль: password123")
    print("2. Email: anna@example.com | Пароль: anna123")
    print("3. Email: maxim@example.com | Пароль: maxim123")
    print("\n🌐 Откройте в браузере: http://localhost:5000")
    print("=" * 60)

    app.run(debug=True, host='0.0.0.0', port=5000)