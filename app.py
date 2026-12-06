"""CSE 412 Project - Group 41
Student Club Membership and Event Attendance Management System
Flask backend: logins, clubs, memberships, events and attendance

Run: python app.py
Then open http://127.0.0.1:5000
"""

import os
from functools import wraps

import psycopg
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from psycopg.rows import dict_row

# SETUP

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "cse412-group41-dev")

# Database name (logs in using PGUSER and PGPASSWORD)
DB_NAME = os.environ.get("DB_NAME", "club_db")

CONSTRAINT_MESSAGES = {
    "student_pkey": "That student ID already has an account.",
    "student_email_key": "That email already has an account.",
    "student_email_check": "Please enter a valid email.",
    "club_club_name_key": "A club with that name already exists.",
    "event_end_after_start": "The end time has to be after the start time.",
    "attendance_pkey": "That student is already signed up for this event.",
}


# DATABASE


def get_db():
    if "db" not in g:
        g.db = psycopg.connect(dbname=DB_NAME, row_factory=dict_row)
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    rows = get_db().execute(sql, args).fetchall()
    if one:
        return rows[0] if rows else None
    return rows


# Run INSERT, UPDATE and DELETE statements in one transaction (False if any are rejected)
def execute(*statements):
    db = get_db()
    try:
        with db.cursor() as cur:
            for sql, args in statements:
                cur.execute(sql, args)
            result = cur.fetchone() if cur.description else cur.rowcount
        db.commit()
        return result
    except (psycopg.errors.IntegrityError, psycopg.errors.DataError) as error:
        db.rollback()
        flash(error_message(error), "error")
        return False


def error_message(error):
    constraint = error.diag.constraint_name
    if constraint in CONSTRAINT_MESSAGES:
        return CONSTRAINT_MESSAGES[constraint]
    if isinstance(error, psycopg.errors.ForeignKeyViolation):
        return "This can't be deleted because other records still use it (so their history is kept)."
    return "Something in the form isn't valid, please check it and try again."


# LOGINS


def current_user():
    if "student_id" not in session:
        return None
    if "user" not in g:
        g.user = query(
            """SELECT student_id, name, email, is_admin FROM student
WHERE student_id = %s""",
            (session["student_id"],),
            one=True,
        )
    return g.user


@app.context_processor
def add_user():
    return {"user": current_user()}


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user()["is_admin"]:
            abort(403)
        return view(*args, **kwargs)

    return wrapper


# Check if the user can manage a club (an active officer of it, or an admin)
def can_manage(club_id):
    user = current_user()
    if user["is_admin"]:
        return True
    officer = query(
        """SELECT 1 FROM membership
WHERE student_id = %s AND club_id = %s AND role = 'officer' AND status = 'active'""",
        (user["student_id"], club_id),
        one=True,
    )
    return officer is not None


def require_manager(club_id):
    if not can_manage(club_id):
        abort(403)


# Login handler
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # Hash the typed password with the stored salt and compare
        user = query(
            """SELECT student_id FROM student
WHERE email = %s AND password = crypt(%s, password)""",
            (request.form["email"].strip().lower(), request.form["password"]),
            one=True,
        )
        if user:
            session.clear()
            session["student_id"] = user["student_id"]
            return redirect(url_for("dashboard"))
        flash("Wrong email or password.", "error")
    return render_template("login.html")


# Sign up handler (creates a student account)
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        form = request.form
        student_id = form["student_id"].strip()
        if not student_id.isdigit() or len(student_id) != 10:
            flash("Your ASU ID should be 10 digits.", "error")
        elif len(form["password"]) < 8:
            flash("Your password should be at least 8 characters.", "error")
        elif execute(
            (
                # Hash the password with bcrypt before storing it
                """INSERT INTO student (student_id, name, email, password)
VALUES (%s, %s, %s, crypt(%s, gen_salt('bf')))""",
                (
                    int(student_id),
                    form["name"].strip(),
                    form["email"].strip().lower(),
                    form["password"],
                ),
            )
        ):
            session.clear()
            session["student_id"] = int(student_id)
            flash("Welcome! Your account is ready.", "success")
            return redirect(url_for("dashboard"))
    return render_template("signup.html")


# Logout handler
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# DASHBOARD


# Show a student's clubs and events
def student_page(student_id):
    student = query(
        """SELECT student_id, name, email, is_admin FROM student
WHERE student_id = %s""",
        (student_id,),
        one=True,
    )
    if student is None:
        abort(404)

    memberships = query(
        """SELECT c.club_id, c.club_name, c.category, m.role, m.status, m.join_date FROM membership m
JOIN club c ON c.club_id = m.club_id
WHERE m.student_id = %s
ORDER BY m.status = 'withdrawn', c.club_name, m.join_date""",
        (student_id,),
    )

    upcoming = query(
        """SELECT e.event_id, e.event_name, e.event_date, e.start_time, e.end_time, e.location, c.club_name, a.attendance_status FROM event e
JOIN club c ON c.club_id = e.club_id
LEFT JOIN attendance a ON a.event_id = e.event_id AND a.student_id = %s
WHERE e.event_date >= CURRENT_DATE AND (a.student_id IS NOT NULL OR e.club_id IN (SELECT club_id FROM membership WHERE student_id = %s AND status = 'active'))
ORDER BY e.event_date, e.start_time""",
        (student_id, student_id),
    )

    past = query(
        """SELECT e.event_id, e.event_name, e.event_date, c.club_name, a.attendance_status FROM attendance a
JOIN event e ON e.event_id = a.event_id
JOIN club c ON c.club_id = e.club_id
WHERE a.student_id = %s AND e.event_date < CURRENT_DATE
ORDER BY e.event_date DESC""",
        (student_id,),
    )
    return render_template(
        "dashboard.html",
        student=student,
        memberships=memberships,
        upcoming=upcoming,
        past=past,
    )


# Dashboard of the logged in student
@app.route("/")
@login_required
def dashboard():
    return student_page(current_user()["student_id"])


# Any student's dashboard (admins only)
@app.route("/students/<int:student_id>")
@admin_required
def student(student_id):
    return student_page(student_id)


# CLUBS


# Club list with search
@app.route("/clubs")
@login_required
def clubs():
    search = request.args.get("q", "").strip()

    rows = query(
        """SELECT c.club_id, c.club_name, c.category, c.description, COUNT(DISTINCT m.membership_id) AS members, COUNT(DISTINCT e.event_id) AS upcoming, MAX(mine.role) AS my_role FROM club c
LEFT JOIN membership m ON m.club_id = c.club_id AND m.status = 'active'
LEFT JOIN event e ON e.club_id = c.club_id AND e.event_date >= CURRENT_DATE
LEFT JOIN membership mine ON mine.club_id = c.club_id AND mine.student_id = %s AND mine.status <> 'withdrawn'
WHERE c.club_name ILIKE %s OR c.description ILIKE %s
GROUP BY c.club_id
ORDER BY c.club_name""",
        (current_user()["student_id"], f"%{search}%", f"%{search}%"),
    )
    return render_template("clubs.html", clubs=rows, search=search)


# Club page
@app.route("/clubs/<int:club_id>")
@login_required
def club(club_id):
    user = current_user()
    club = query(
        """SELECT * FROM club
WHERE club_id = %s""",
        (club_id,),
        one=True,
    )
    if club is None:
        abort(404)

    membership = query(
        """SELECT * FROM membership
WHERE club_id = %s AND student_id = %s AND status <> 'withdrawn'""",
        (club_id, user["student_id"]),
        one=True,
    )

    events = query(
        """SELECT e.*, e.event_date >= CURRENT_DATE AS is_upcoming, COUNT(a.student_id) AS signups, MAX(mine.attendance_status) AS my_status FROM event e
LEFT JOIN attendance a ON a.event_id = e.event_id
LEFT JOIN attendance mine ON mine.event_id = e.event_id AND mine.student_id = %s
WHERE e.club_id = %s
GROUP BY e.event_id
ORDER BY e.event_date DESC, e.start_time""",
        (user["student_id"], club_id),
    )

    manager = can_manage(club_id)
    members = []
    if manager:
        members = query(
            """SELECT m.membership_id, s.student_id, s.name, s.email, m.role, m.status, m.join_date FROM membership m
JOIN student s ON s.student_id = m.student_id
WHERE m.club_id = %s
ORDER BY m.status = 'withdrawn', m.role DESC, s.name""",
            (club_id,),
        )
    return render_template(
        "club.html",
        club=club,
        membership=membership,
        events=events,
        members=members,
        manager=manager,
    )


# Join handler
@app.route("/clubs/<int:club_id>/join", methods=["POST"])
@login_required
def join_club(club_id):
    student_id = current_user()["student_id"]

    # Only one current membership per club (not checked in the db, so checked here)
    current = query(
        """SELECT 1 FROM membership
WHERE club_id = %s AND student_id = %s AND status <> 'withdrawn'""",
        (club_id, student_id),
        one=True,
    )
    if current:
        flash("You're already a member of this club.", "error")
    elif execute(
        (
            """INSERT INTO membership (student_id, club_id)
VALUES (%s, %s)""",
            (student_id, club_id),
        )
    ):
        flash("You joined the club.", "success")
    return redirect(url_for("club", club_id=club_id))


# Withdraw handler
@app.route("/clubs/<int:club_id>/withdraw", methods=["POST"])
@login_required
def withdraw_club(club_id):
    # Keep the row as history and only change its status
    if execute(
        (
            """UPDATE membership SET status = 'withdrawn'
WHERE club_id = %s AND student_id = %s AND status <> 'withdrawn'""",
            (club_id, current_user()["student_id"]),
        )
    ):
        flash("You withdrew from the club.", "success")
    return redirect(url_for("club", club_id=club_id))


# New club handler (admins only)
@app.route("/clubs/new", methods=["GET", "POST"])
@admin_required
def new_club():
    if request.method == "POST":
        form = request.form
        club = execute(
            (
                """INSERT INTO club (club_name, category, description)
VALUES (%s, %s, %s) RETURNING club_id""",
                (
                    form["club_name"].strip(),
                    form["category"].strip(),
                    form["description"].strip() or None,
                ),
            )
        )
        if club:
            flash("Club created. Assign its officers below.", "success")
            return redirect(url_for("club", club_id=club["club_id"]))
    return render_template("club_form.html", club=request.form)


# Edit club handler
@app.route("/clubs/<int:club_id>/edit", methods=["GET", "POST"])
@login_required
def edit_club(club_id):
    require_manager(club_id)
    club = query(
        """SELECT * FROM club
WHERE club_id = %s""",
        (club_id,),
        one=True,
    )
    if request.method == "POST":
        form = request.form
        if execute(
            (
                """UPDATE club SET club_name = %s, category = %s, description = %s
WHERE club_id = %s""",
                (
                    form["club_name"].strip(),
                    form["category"].strip(),
                    form["description"].strip() or None,
                    club_id,
                ),
            )
        ):
            flash("Club updated.", "success")
            return redirect(url_for("club", club_id=club_id))
        club = form
    return render_template("club_form.html", club=club, club_id=club_id)


# Delete club handler (admins only)
@app.route("/clubs/<int:club_id>/delete", methods=["POST"])
@admin_required
def delete_club(club_id):
    # The foreign keys block this if the club still has members or events
    if execute(
        (
            """DELETE FROM club
WHERE club_id = %s""",
            (club_id,),
        )
    ):
        flash("Club deleted.", "success")
        return redirect(url_for("clubs"))
    return redirect(url_for("club", club_id=club_id))


# MEMBERS


# Membership change handler
@app.route("/memberships/<int:membership_id>", methods=["POST"])
@login_required
def update_membership(membership_id):
    membership = query(
        """SELECT * FROM membership
WHERE membership_id = %s""",
        (membership_id,),
        one=True,
    )
    if membership is None:
        abort(404)
    require_manager(membership["club_id"])

    # Officers can change the status, only admins can change the role
    status = request.form.get("status", membership["status"])
    role = (
        request.form.get("role", membership["role"])
        if current_user()["is_admin"]
        else membership["role"]
    )
    if execute(
        (
            """UPDATE membership SET status = %s, role = %s
WHERE membership_id = %s""",
            (status, role, membership_id),
        )
    ):
        flash("Membership updated.", "success")
    return redirect(url_for("club", club_id=membership["club_id"]))


# Assign officer handler (admins only)
@app.route("/clubs/<int:club_id>/officers", methods=["POST"])
@admin_required
def add_officer(club_id):
    student = find_student(request.form["student"])
    if student is None:
        flash("No student has that ID or email.", "error")
        return redirect(url_for("club", club_id=club_id))

    current = query(
        """SELECT membership_id FROM membership
WHERE club_id = %s AND student_id = %s AND status <> 'withdrawn'""",
        (club_id, student["student_id"]),
        one=True,
    )
    if current:
        done = execute(
            (
                """UPDATE membership SET role = 'officer', status = 'active'
WHERE membership_id = %s""",
                (current["membership_id"],),
            )
        )
    else:
        done = execute(
            (
                """INSERT INTO membership (student_id, club_id, role)
VALUES (%s, %s, 'officer')""",
                (student["student_id"], club_id),
            )
        )
    if done:
        flash(f"{student['name']} is now an officer.", "success")
    return redirect(url_for("club", club_id=club_id))


def find_student(text):
    text = text.strip().lower()
    if text.isdigit():
        if len(text) > 10:
            return None
        return query(
            """SELECT student_id, name FROM student
WHERE student_id = %s""",
            (int(text),),
            one=True,
        )
    return query(
        """SELECT student_id, name FROM student
WHERE email = %s""",
        (text,),
        one=True,
    )


# EVENTS


# Event list
@app.route("/events")
@login_required
def events():
    past = request.args.get("show") == "past"

    rows = query(
        f"""SELECT e.*, c.club_name, COUNT(a.student_id) AS signups, MAX(mine.attendance_status) AS my_status FROM event e
JOIN club c ON c.club_id = e.club_id
LEFT JOIN attendance a ON a.event_id = e.event_id
LEFT JOIN attendance mine ON mine.event_id = e.event_id AND mine.student_id = %s
WHERE e.event_date {"<" if past else ">="} CURRENT_DATE
GROUP BY e.event_id, c.club_id
ORDER BY e.event_date {"DESC" if past else ""}, e.start_time""",
        (current_user()["student_id"],),
    )
    return render_template("events.html", events=rows, past=past)


def get_event(event_id):
    event = query(
        """SELECT e.*, c.club_name, e.event_date >= CURRENT_DATE AS is_upcoming FROM event e
JOIN club c ON c.club_id = e.club_id
WHERE e.event_id = %s""",
        (event_id,),
        one=True,
    )
    if event is None:
        abort(404)
    return event


# Event page
@app.route("/events/<int:event_id>")
@login_required
def event(event_id):
    event = get_event(event_id)
    my_status = query(
        """SELECT attendance_status FROM attendance
WHERE event_id = %s AND student_id = %s""",
        (event_id, current_user()["student_id"]),
        one=True,
    )

    manager = can_manage(event["club_id"])
    attendees = []
    if manager:
        attendees = query(
            """SELECT s.student_id, s.name, s.email, a.attendance_status FROM attendance a
JOIN student s ON s.student_id = a.student_id
WHERE a.event_id = %s
ORDER BY s.name""",
            (event_id,),
        )
    count = query(
        """SELECT COUNT(*) AS n FROM attendance
WHERE event_id = %s""",
        (event_id,),
        one=True,
    )["n"]
    return render_template(
        "event.html",
        event=event,
        my_status=my_status,
        manager=manager,
        attendees=attendees,
        signups=count,
    )


# Event sign-up handler
@app.route("/events/<int:event_id>/register", methods=["POST"])
@login_required
def register_event(event_id):
    if not get_event(event_id)["is_upcoming"]:
        flash("This event already happened.", "error")
    elif execute(
        (
            """INSERT INTO attendance (student_id, event_id)
VALUES (%s, %s)""",
            (current_user()["student_id"], event_id),
        )
    ):
        flash("You're signed up!", "success")
    return redirect(request.referrer or url_for("event", event_id=event_id))


# Cancel sign-up handler
@app.route("/events/<int:event_id>/cancel", methods=["POST"])
@login_required
def cancel_registration(event_id):
    # Only sign-ups for upcoming events can be cancelled, not recorded attendance
    if not get_event(event_id)["is_upcoming"]:
        flash("This event already happened.", "error")
    elif execute(
        (
            """DELETE FROM attendance
WHERE event_id = %s AND student_id = %s AND attendance_status = 'registered'""",
            (event_id, current_user()["student_id"]),
        )
    ):
        flash("Your sign-up was cancelled.", "success")
    return redirect(request.referrer or url_for("event", event_id=event_id))


def event_values(form):
    return (
        form["event_name"].strip(),
        form["description"].strip() or None,
        form["event_date"],
        form["start_time"],
        form["end_time"],
        form["location"].strip(),
    )


# New event handler
@app.route("/clubs/<int:club_id>/events/new", methods=["GET", "POST"])
@login_required
def new_event(club_id):
    require_manager(club_id)
    club = query(
        """SELECT club_id, club_name FROM club
WHERE club_id = %s""",
        (club_id,),
        one=True,
    )
    if request.method == "POST":
        event = execute(
            (
                """INSERT INTO event (event_name, description, event_date, start_time, end_time, location, club_id)
VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING event_id""",
                (*event_values(request.form), club_id),
            )
        )
        if event:
            flash("Event created.", "success")
            return redirect(url_for("event", event_id=event["event_id"]))
    return render_template("event_form.html", club=club, event=request.form)


# Edit event handler
@app.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@login_required
def edit_event(event_id):
    event = get_event(event_id)
    require_manager(event["club_id"])
    club = {"club_id": event["club_id"], "club_name": event["club_name"]}
    if request.method == "POST":
        if execute(
            (
                """UPDATE event SET event_name = %s, description = %s, event_date = %s, start_time = %s, end_time = %s, location = %s
WHERE event_id = %s""",
                (*event_values(request.form), event_id),
            )
        ):
            flash("Event updated.", "success")
            return redirect(url_for("event", event_id=event_id))
        event = request.form
    return render_template("event_form.html", club=club, event=event, event_id=event_id)


# Delete event handler
@app.route("/events/<int:event_id>/delete", methods=["POST"])
@login_required
def delete_event(event_id):
    event = get_event(event_id)
    require_manager(event["club_id"])

    # Remove its sign-ups first (attendance can't point to a deleted event)
    if execute(
        (
            """DELETE FROM attendance
WHERE event_id = %s""",
            (event_id,),
        ),
        (
            """DELETE FROM event
WHERE event_id = %s""",
            (event_id,),
        ),
    ):
        flash("Event deleted.", "success")
    return redirect(url_for("club", club_id=event["club_id"]))


# ATTENDANCE


# Save attendance handler
@app.route("/events/<int:event_id>/attendance", methods=["POST"])
@login_required
def save_attendance(event_id):
    require_manager(get_event(event_id)["club_id"])

    statements = [
        (
            """UPDATE attendance SET attendance_status = %s
WHERE event_id = %s AND student_id = %s""",
            (status, event_id, int(key.removeprefix("status_"))),
        )
        for key, status in request.form.items()
        if key.startswith("status_")
    ]
    if statements and execute(*statements):
        flash("Attendance saved.", "success")
    return redirect(url_for("event", event_id=event_id))


# Add attendee handler
@app.route("/events/<int:event_id>/attendees", methods=["POST"])
@login_required
def add_attendee(event_id):
    require_manager(get_event(event_id)["club_id"])
    student = find_student(request.form["student"])
    if student is None:
        flash("No student has that ID or email.", "error")
    elif execute(
        (
            """INSERT INTO attendance (student_id, event_id, attendance_status)
VALUES (%s, %s, %s)""",
            (student["student_id"], event_id, request.form["status"]),
        )
    ):
        flash(f"Added {student['name']}.", "success")
    return redirect(url_for("event", event_id=event_id))


# Remove attendee handler
@app.route("/events/<int:event_id>/attendees/<int:student_id>/remove", methods=["POST"])
@login_required
def remove_attendee(event_id, student_id):
    require_manager(get_event(event_id)["club_id"])
    if execute(
        (
            """DELETE FROM attendance
WHERE event_id = %s AND student_id = %s""",
            (event_id, student_id),
        )
    ):
        flash("Attendee removed.", "success")
    return redirect(url_for("event", event_id=event_id))


# ADMIN


# Admin overview
@app.route("/admin")
@admin_required
def admin():
    clubs = query(
        """SELECT c.club_id, c.club_name, COUNT(DISTINCT m.membership_id) AS members, COUNT(DISTINCT e.event_id) AS events FROM club c
LEFT JOIN membership m ON m.club_id = c.club_id AND m.status = 'active'
LEFT JOIN event e ON e.club_id = c.club_id
GROUP BY c.club_id
ORDER BY c.club_name"""
    )

    students = query(
        """SELECT s.student_id, s.name, s.email, s.is_admin, COUNT(DISTINCT m.membership_id) AS clubs, COUNT(DISTINCT a.event_id) AS present FROM student s
LEFT JOIN membership m ON m.student_id = s.student_id AND m.status = 'active'
LEFT JOIN attendance a ON a.student_id = s.student_id AND a.attendance_status = 'present'
GROUP BY s.student_id
ORDER BY s.name"""
    )
    return render_template("admin.html", clubs=clubs, students=students)


# TEMPLATE HELPERS


@app.template_filter("date")
def format_date(value):
    return f"{value:%a, %b} {value.day}, {value.year}"


@app.template_filter("time")
def format_time(value):
    return value.strftime("%I:%M %p").lstrip("0")


@app.errorhandler(403)
def forbidden(error):
    return render_template(
        "error.html", message="You don't have access to that page."
    ), 403


@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", message="That page doesn't exist."), 404


if __name__ == "__main__":
    app.run(debug=True)
