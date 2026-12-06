-- CSE 412 Project, Group 41
-- Student Club Membership and Event Attendance Management System

DROP TABLE IF EXISTS attendance, event, membership, club, student;

-- Needed for crypt() and gen_salt() (password hashing)
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- student_id is the ASU ID, so it isn't auto-generated
-- Since bcrypt hashes are 60 characters, anything shorter would be a plain text password, so it's rejected
CREATE TABLE student (
    student_id INTEGER PRIMARY KEY CHECK (student_id > 0),
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE CHECK (email LIKE '_%@_%._%'),
    password VARCHAR(255) NOT NULL CHECK (char_length(password) >= 60),
    is_admin BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE club (
    club_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    club_name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    category VARCHAR(50) NOT NULL
);

-- Holds and Belongs To are the two foreign keys.
-- Leaving a club sets status to 'withdrawn' instead of deleting the row.
CREATE TABLE membership (
    membership_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES student (student_id) ON DELETE NO ACTION,
    club_id INTEGER NOT NULL REFERENCES club (club_id) ON DELETE NO ACTION,
    join_date DATE NOT NULL DEFAULT CURRENT_DATE,
    status VARCHAR(10) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'withdrawn')),
    role VARCHAR(10) NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'officer'))
);

-- Organizes is the club_id foreign key
CREATE TABLE event (
    event_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    club_id INTEGER NOT NULL REFERENCES club (club_id) ON DELETE NO ACTION,
    event_name VARCHAR(150) NOT NULL,
    description TEXT,
    event_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    location VARCHAR(150) NOT NULL,
    CONSTRAINT event_end_after_start CHECK (end_time > start_time)
);

-- Attends relationship, one row per student per event
CREATE TABLE attendance (
    student_id INTEGER NOT NULL REFERENCES student (student_id) ON DELETE NO ACTION,
    event_id INTEGER NOT NULL REFERENCES event (event_id) ON DELETE NO ACTION,
    attendance_status VARCHAR(10) NOT NULL DEFAULT 'registered' CHECK (attendance_status IN ('registered', 'present', 'absent')),
    PRIMARY KEY (student_id, event_id)
);
