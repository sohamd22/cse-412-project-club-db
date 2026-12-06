# Sun Devil Central - CSE 412 Group 41

Student Club Membership and Event Attendance Management System. A Flask web app where students join clubs and sign up for events, club officers manage their clubs, events and attendance, and admins manage everything.

## Files

- `app.py` - the Flask backend (logins, clubs, memberships, events, attendance and admin pages).
- `setup_db.py` - creates the tables and loads the sample data.
- `database/schema.sql` - the tables, keys and constraints.
- `database/seed.sql` - the sample data.
- `templates/` - the HTML pages (Jinja templates).
- `static/` - the CSS.
- `requirements.txt` - Python packages (flask, psycopg).



## Setup

You need PostgreSQL and Python 3. Run these from this folder.

### macOS / Linux

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

If your PostgreSQL needs a login, set it (psycopg reads these automatically):

```
export PGUSER=your_username
export PGPASSWORD=your_password
```

Create the database and load the sample data:

```
createdb club_db
python setup_db.py
```



### Windows (Command Prompt)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

If your PostgreSQL needs a login, set it (psycopg reads these automatically):

```
set PGUSER=your_username
set PGPASSWORD=your_password
```

Create the database and load the sample data:

```
createdb club_db
python setup_db.py
```

If `createdb` isn't found, create the database in psql or pgAdmin's query tool with `CREATE DATABASE club_db;` instead, then run `python setup_db.py`.

Running `setup_db.py` again resets the database to the sample data.

## Running the app

```
python app.py
```

Then open [http://127.0.0.1:5000](http://127.0.0.1:5000).

## Test accounts

Every sample account uses the password `ClubDemo2026!`.


| Role                                       | Name             | Email                                             |
| ------------------------------------------ | ---------------- | ------------------------------------------------- |
| Admin                                      | Debopam Banerjee | [dbanerjee76@asu.edu](mailto:dbanerjee76@asu.edu) |
| Officer of Hacker Devils and DevLabs       | Soham Daga       | [sdaga4@asu.edu](mailto:sdaga4@asu.edu)           |
| Officer of The AI Society (member of SoDA) | Ronak Koyani     | [rkoyani42@asu.edu](mailto:rkoyani42@asu.edu)     |
| Member of WiCS and The AI Society          | Kashish Bhutani  | [kbhutani17@asu.edu](mailto:kbhutani17@asu.edu)   |


You can also create a new student account from the Sign up page.

## Features

- **Students** can log in or sign up, browse and search clubs, join or withdraw from clubs, sign up for events or cancel their sign-up, and see their clubs and events on their dashboard.
- **Officers** can edit their club, create, edit and delete its events, see its members and mark them active or inactive, and record attendance (present or absent) or add walk-ins.
- **Admins** can do everything officers can for every club, create and delete clubs, assign officers, and see every club and student, including each student's clubs and events.

Users can log in with their email and password, and passwords are hashed before they're stored. The backend uses parameterized queries to prevent SQL injection. When a student withdraws from a club, their membership status is changed to "withdrawn" instead of deleting the record, so that way we can retain the membership history.