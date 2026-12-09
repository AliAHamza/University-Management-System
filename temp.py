# -*- coding: utf-8 -*-
"""
==========================================================================
 EduPro  -  نظام شؤون الجامعة (SDB601 - F25 - Assignment 1)
 Oracle + Python (tkinter / ttk + oracledb)
==========================================================================
 المكتبات المطلوبة:
     pip install oracledb
 (tkinter و ttk تأتيان مع Python / Anaconda / Spyder مسبقاً)

 التشغيل في Spyder:
     افتح الملف edupro.py ثم اضغط F5 (Run File).

 قبل التشغيل: عدّل إعدادات الاتصال في القسم الموضح أدناه،
 أو أدخلها من صفحة «الإعدادات» أسفل القائمة الجانبية في البرنامج.

 ملاحظة: هذا الإصدار يعتمد جداول ملف sql.sql كما هي (البادئة UA_)،
 ويعمل بالمستخدم المعرّف في إعدادات الاتصال (الافتراضي system).
==========================================================================
"""

import csv
import queue
import threading
import tkinter as tk
from datetime import datetime, date, timedelta
from tkinter import ttk, messagebox

import oracledb

# ==========================================================================
#  إعدادات الاتصال بقاعدة البيانات (عدّلها هنا)
# ==========================================================================
DB_USER = "system"                      # اسم مستخدم Oracle
DB_PASSWORD = "sa123456"                # كلمة المرور
DB_DSN = "localhost:1521/orcl"          # host:port/service_name
# ==========================================================================

APP_TITLE = "EduPro"
VIEW_NAME = "V_UA_RESULTS_2025"
TRIGGER_NAME = "TRG_UA_TEST_DATE_GUARD"

# ---------- ألوان وخطوط هادئة ومتناسقة ----------
CLR_BG = "#F3F6FA"
CLR_HEADER = "#1F3A5F"
CLR_ACCENT = "#2A7F9E"
CLR_ACCENT_DARK = "#1E6580"
CLR_OK = "#2E7D32"
CLR_ERR = "#B3261E"
CLR_WARN = "#B26A00"
CLR_TEXT = "#1B2733"
CLR_ROW_ALT = "#EAF1F8"

FONT_UI = ("Tahoma", 10)
FONT_BOLD = ("Tahoma", 10, "bold")
FONT_TITLE = ("Tahoma", 18, "bold")
FONT_SUB = ("Tahoma", 10)
FONT_MONO = ("Consolas", 10)

# ==========================================================================
#  تعريف الجداول (كما في ملف sql.sql) وترتيب الإنشاء
# ==========================================================================
TABLES = [
    "UA_PERSON", "UA_ADMIN_STAFF", "UA_FACULTY", "UA_DEPT", "UA_PROFESSOR",
    "UA_LEARNER", "UA_SUBJECT", "UA_SUBJECT_REQ", "UA_TERM", "UA_TEACH_ASSIGN",
    "UA_REGISTRATION", "UA_COURSE_RESULT", "UA_TEST_KIND", "UA_TEST",
    "UA_TEST_MARK", "UA_PROF_TRANSFER",
]
DROP_ORDER = list(reversed(TABLES))

# أعمدة لها قيمة افتراضية في التصميم (تُترك فارغة ليأخذ Oracle القيمة الافتراضية)
DEFAULTED_COLUMNS = {
    "UA_PERSON": ["ACC_STATUS"],
    "UA_REGISTRATION": ["REG_STATE"],
}

DDL_STATEMENTS = [
    ("CREATE TABLE UA_PERSON", """
CREATE TABLE UA_PERSON (
  person_no  NUMBER(8),
  first_name  VARCHAR2(20) NOT NULL,
  second_name  VARCHAR2(20) NOT NULL,
  last_name  VARCHAR2(20) NOT NULL,
  birth_dt   DATE,
  home_addr  VARCHAR2(120),
  phone_no   VARCHAR2(20),
  CONSTRAINT pk_ua_person PRIMARY KEY (person_no)
)"""),
    ("ALTER TABLE UA_PERSON (soft delete columns)", """
ALTER TABLE UA_PERSON ADD (
  acc_status         VARCHAR2(12) DEFAULT 'ACTIVE' NOT NULL,
  acc_status_dt      DATE,
  acc_status_reason  VARCHAR2(200),
  acc_status_by      NUMBER(8)
)"""),
    ("ALTER TABLE UA_PERSON ADD ck_ua_person_status", """
ALTER TABLE UA_PERSON ADD CONSTRAINT ck_ua_person_status
  CHECK (acc_status IN ('ACTIVE','SUSPENDED','DISMISSED','WITHDRAWN'))"""),
    ("CREATE TABLE UA_ADMIN_STAFF", """
CREATE TABLE UA_ADMIN_STAFF (
  staff_no   NUMBER(8),
  job_title  VARCHAR2(60),
  hire_dt    DATE,
  email        VARCHAR2(100),
  CONSTRAINT pk_ua_admin   PRIMARY KEY (staff_no),
  CONSTRAINT fk_ua_admin_p FOREIGN KEY (staff_no) REFERENCES UA_PERSON (person_no)
)"""),
    ("ALTER TABLE UA_PERSON ADD fk_ua_person_stby", """
ALTER TABLE UA_PERSON ADD CONSTRAINT fk_ua_person_stby
  FOREIGN KEY (acc_status_by) REFERENCES UA_ADMIN_STAFF (staff_no)"""),
    ("CREATE TABLE UA_FACULTY", """
CREATE TABLE UA_FACULTY (
  fac_no     NUMBER(4),
  fac_title  VARCHAR2(60) NOT NULL,
  fac_place  VARCHAR2(80),
  CONSTRAINT pk_ua_faculty PRIMARY KEY (fac_no)
)"""),
    ("CREATE TABLE UA_DEPT", """
CREATE TABLE UA_DEPT (
  dept_no      NUMBER(4),
  dept_title   VARCHAR2(60) NOT NULL,
  fac_ref      NUMBER(4) NOT NULL,
  chair_ref    NUMBER(8),
  study_years  NUMBER(2),
  CONSTRAINT pk_ua_dept     PRIMARY KEY (dept_no),
  CONSTRAINT fk_ua_dept_fac FOREIGN KEY (fac_ref) REFERENCES UA_FACULTY (fac_no)
)"""),
    ("CREATE TABLE UA_PROFESSOR", """
CREATE TABLE UA_PROFESSOR (
  prof_no      NUMBER(8),
  monthly_pay  NUMBER(10,2),
  hire_dt      DATE,
  email        VARCHAR2(100),
  dept_ref     NUMBER(4) NOT NULL,
  hired_by     NUMBER(8),
  CONSTRAINT pk_ua_prof      PRIMARY KEY (prof_no),
  CONSTRAINT fk_ua_prof_p    FOREIGN KEY (prof_no)  REFERENCES UA_PERSON (person_no),
  CONSTRAINT fk_ua_prof_dept FOREIGN KEY (dept_ref) REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_prof_adm  FOREIGN KEY (hired_by) REFERENCES UA_ADMIN_STAFF (staff_no)
)"""),
    ("CREATE TABLE UA_LEARNER", """
CREATE TABLE UA_LEARNER (
  learner_no   NUMBER(8),
  email        VARCHAR2(100),
  enroll_dt    DATE NOT NULL,
  dept_ref     NUMBER(4) NOT NULL,
  admitted_by  NUMBER(8),
  CONSTRAINT pk_ua_learner      PRIMARY KEY (learner_no),
  CONSTRAINT uq_ua_learner_mail UNIQUE (email),
  CONSTRAINT fk_ua_learner_p    FOREIGN KEY (learner_no)  REFERENCES UA_PERSON (person_no),
  CONSTRAINT fk_ua_learner_dept FOREIGN KEY (dept_ref)    REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_learner_adm  FOREIGN KEY (admitted_by) REFERENCES UA_ADMIN_STAFF (staff_no)
)"""),
    ("ALTER TABLE UA_DEPT ADD fk_ua_dept_chair (circular FK)", """
ALTER TABLE UA_DEPT ADD CONSTRAINT fk_ua_dept_chair
  FOREIGN KEY (chair_ref) REFERENCES UA_PROFESSOR (prof_no)"""),
    ("CREATE TABLE UA_SUBJECT", """
CREATE TABLE UA_SUBJECT (
  subj_no     NUMBER(5),
  subj_title  VARCHAR2(80) NOT NULL,
  credit_hrs  NUMBER(2),
  subj_desc   VARCHAR2(300),
  dept_ref    NUMBER(4) NOT NULL,
  CONSTRAINT pk_ua_subject      PRIMARY KEY (subj_no),
  CONSTRAINT fk_ua_subject_dept FOREIGN KEY (dept_ref) REFERENCES UA_DEPT (dept_no)
)"""),
    ("CREATE TABLE UA_SUBJECT_REQ", """
CREATE TABLE UA_SUBJECT_REQ (
  subj_ref  NUMBER(5),
  req_ref   NUMBER(5),
  CONSTRAINT pk_ua_subj_req    PRIMARY KEY (subj_ref, req_ref),
  CONSTRAINT fk_ua_subj_req_s  FOREIGN KEY (subj_ref) REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_subj_req_r  FOREIGN KEY (req_ref)  REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT ck_ua_subj_req    CHECK (subj_ref <> req_ref)
)"""),
    ("CREATE TABLE UA_TERM", """
CREATE TABLE UA_TERM (
  term_no     NUMBER(4),
  term_title  VARCHAR2(20) NOT NULL,
  term_year   NUMBER(4) NOT NULL,
  CONSTRAINT pk_ua_term PRIMARY KEY (term_no),
  CONSTRAINT uq_ua_term UNIQUE (term_title, term_year)
)"""),
    ("CREATE TABLE UA_TEACH_ASSIGN", """
CREATE TABLE UA_TEACH_ASSIGN (
  prof_ref  NUMBER(8),
  subj_ref  NUMBER(5),
  term_ref  NUMBER(4),
  CONSTRAINT pk_ua_teach   PRIMARY KEY (prof_ref, subj_ref, term_ref),
  CONSTRAINT fk_ua_teach_p FOREIGN KEY (prof_ref) REFERENCES UA_PROFESSOR (prof_no),
  CONSTRAINT fk_ua_teach_s FOREIGN KEY (subj_ref) REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_teach_t FOREIGN KEY (term_ref) REFERENCES UA_TERM (term_no)
)"""),
    ("CREATE TABLE UA_REGISTRATION", """
CREATE TABLE UA_REGISTRATION (
  reg_no       NUMBER(8),
  learner_ref  NUMBER(8) NOT NULL,
  subj_ref     NUMBER(5) NOT NULL,
  term_ref     NUMBER(4) NOT NULL,
  reg_dt       DATE,
  reg_state    VARCHAR2(10) DEFAULT 'ENROLLED',
  CONSTRAINT pk_ua_reg    PRIMARY KEY (reg_no),
  CONSTRAINT fk_ua_reg_l  FOREIGN KEY (learner_ref) REFERENCES UA_LEARNER (learner_no),
  CONSTRAINT fk_ua_reg_s  FOREIGN KEY (subj_ref)    REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_reg_t  FOREIGN KEY (term_ref)    REFERENCES UA_TERM (term_no),
  CONSTRAINT uq_ua_reg    UNIQUE (learner_ref, subj_ref, term_ref),
  CONSTRAINT ck_ua_reg_st CHECK (reg_state IN ('ENROLLED','COMPLETED','WITHDRAWN'))
)"""),
    ("CREATE TABLE UA_COURSE_RESULT", """
CREATE TABLE UA_COURSE_RESULT (
  reg_ref       NUMBER(8),
  final_mark    NUMBER(5,2),
  grade_letter  VARCHAR2(2),
  pass_flag     CHAR(1),
  CONSTRAINT pk_ua_cres    PRIMARY KEY (reg_ref),
  CONSTRAINT fk_ua_cres_r  FOREIGN KEY (reg_ref) REFERENCES UA_REGISTRATION (reg_no),
  CONSTRAINT ck_ua_cres_pf CHECK (pass_flag IN ('Y','N'))
)"""),
    ("CREATE TABLE UA_TEST_KIND", """
CREATE TABLE UA_TEST_KIND (
  kind_no     NUMBER(2),
  kind_title  VARCHAR2(30) NOT NULL,
  CONSTRAINT pk_ua_tkind PRIMARY KEY (kind_no),
  CONSTRAINT uq_ua_tkind UNIQUE (kind_title)
)"""),
    ("CREATE TABLE UA_TEST", """
CREATE TABLE UA_TEST (
  test_no       NUMBER(6),
  kind_ref      NUMBER(2) NOT NULL,
  subj_ref      NUMBER(5) NOT NULL,
  term_ref      NUMBER(4) NOT NULL,
  test_dt       DATE NOT NULL,
  max_mark      NUMBER(5,2),
  duration_min  NUMBER(4),
  CONSTRAINT pk_ua_test   PRIMARY KEY (test_no),
  CONSTRAINT fk_ua_test_k FOREIGN KEY (kind_ref) REFERENCES UA_TEST_KIND (kind_no),
  CONSTRAINT fk_ua_test_s FOREIGN KEY (subj_ref) REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_test_t FOREIGN KEY (term_ref) REFERENCES UA_TERM (term_no)
)"""),
    ("CREATE TABLE UA_TEST_MARK", """
CREATE TABLE UA_TEST_MARK (
  learner_ref  NUMBER(8),
  test_ref     NUMBER(6),
  mark         NUMBER(5,2),
  CONSTRAINT pk_ua_tmark   PRIMARY KEY (learner_ref, test_ref),
  CONSTRAINT fk_ua_tmark_l FOREIGN KEY (learner_ref) REFERENCES UA_LEARNER (learner_no),
  CONSTRAINT fk_ua_tmark_t FOREIGN KEY (test_ref)    REFERENCES UA_TEST (test_no)
)"""),
    ("CREATE TABLE UA_PROF_TRANSFER", """
CREATE TABLE UA_PROF_TRANSFER (
  transfer_no  NUMBER(8),
  prof_ref     NUMBER(8) NOT NULL,
  from_dept    NUMBER(4) NOT NULL,
  to_dept      NUMBER(4) NOT NULL,
  transfer_dt  DATE NOT NULL,
  approved_by  NUMBER(8) NOT NULL,
  CONSTRAINT pk_ua_ptrans   PRIMARY KEY (transfer_no),
  CONSTRAINT fk_ua_ptrans_p FOREIGN KEY (prof_ref)    REFERENCES UA_PROFESSOR (prof_no),
  CONSTRAINT fk_ua_ptrans_f FOREIGN KEY (from_dept)   REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_ptrans_t FOREIGN KEY (to_dept)     REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_ptrans_a FOREIGN KEY (approved_by) REFERENCES UA_ADMIN_STAFF (staff_no),
  CONSTRAINT ck_ua_ptrans   CHECK (from_dept <> to_dept)
)"""),
    ("ALTER TABLE UA_COURSE_RESULT ADD ck_ua_cres_mark", """
ALTER TABLE UA_COURSE_RESULT ADD CONSTRAINT ck_ua_cres_mark
  CHECK (final_mark BETWEEN 0 AND 100)"""),
    ("ALTER TABLE UA_COURSE_RESULT ADD ck_ua_cres_grade", """
ALTER TABLE UA_COURSE_RESULT ADD CONSTRAINT ck_ua_cres_grade
  CHECK (grade_letter IN ('A','B','C','D','E','F'))"""),
    ("ALTER TABLE UA_TEST ADD ck_ua_test_max", """
ALTER TABLE UA_TEST ADD CONSTRAINT ck_ua_test_max
  CHECK (max_mark > 0)"""),
    ("ALTER TABLE UA_TEST_MARK ADD ck_ua_tmark_mark", """
ALTER TABLE UA_TEST_MARK ADD CONSTRAINT ck_ua_tmark_mark
  CHECK (mark >= 0)"""),
    ("CREATE TRIGGER TRG_UA_MARK_LIMIT (mark <= max_mark)", """
CREATE OR REPLACE TRIGGER TRG_UA_MARK_LIMIT
BEFORE INSERT OR UPDATE OF mark, test_ref ON UA_TEST_MARK
FOR EACH ROW
DECLARE
  v_max UA_TEST.max_mark%TYPE;
BEGIN
  SELECT max_mark INTO v_max FROM UA_TEST WHERE test_no = :NEW.test_ref;
  IF :NEW.mark > v_max THEN
    RAISE_APPLICATION_ERROR(-20002,
      'Invalid mark ' || :NEW.mark || ': it exceeds the maximum mark (' ||
      v_max || ') of test ' || :NEW.test_ref || '. Operation rejected.');
  END IF;
EXCEPTION
  WHEN NO_DATA_FOUND THEN NULL;
END;"""),
    ("CREATE TRIGGER TRG_UA_DEPT_CHAIR (chair belongs to the department)", """
CREATE OR REPLACE TRIGGER TRG_UA_DEPT_CHAIR
BEFORE INSERT OR UPDATE OF chair_ref ON UA_DEPT
FOR EACH ROW
DECLARE
  v_dept UA_PROFESSOR.dept_ref%TYPE;
BEGIN
  IF :NEW.chair_ref IS NOT NULL THEN
    SELECT dept_ref INTO v_dept FROM UA_PROFESSOR WHERE prof_no = :NEW.chair_ref;
    IF v_dept <> :NEW.dept_no THEN
      RAISE_APPLICATION_ERROR(-20003,
        'Invalid chair: professor ' || :NEW.chair_ref ||
        ' does not work in department ' || :NEW.dept_no || '. Operation rejected.');
    END IF;
  END IF;
EXCEPTION
  WHEN NO_DATA_FOUND THEN NULL;
END;"""),
    ("CREATE TRIGGER TRG_UA_PROF_CHAIR_MOVE (a chair cannot leave his department)", """
CREATE OR REPLACE TRIGGER TRG_UA_PROF_CHAIR_MOVE
BEFORE UPDATE OF dept_ref ON UA_PROFESSOR
FOR EACH ROW
DECLARE
  v_cnt NUMBER;
BEGIN
  IF :NEW.dept_ref <> :OLD.dept_ref THEN
    SELECT COUNT(*) INTO v_cnt FROM UA_DEPT
     WHERE chair_ref = :OLD.prof_no AND dept_no = :OLD.dept_ref;
    IF v_cnt > 0 THEN
      RAISE_APPLICATION_ERROR(-20004,
        'Professor ' || :OLD.prof_no || ' is the chair of department ' ||
        :OLD.dept_ref || ' and cannot be moved before a new chair is appointed.');
    END IF;
  END IF;
END;"""),
]

# أكواد ORA التي تعني "العنصر موجود مسبقاً" فنتجاوزها دون اعتبارها خطأً
ALREADY_EXISTS_CODES = {955, 2260, 2264, 2275, 1430}

# ==========================================================================
#  البيانات التجريبية (نفس محتوى ملف 02_insert_data.sql حرفياً)
#  كل عنصر: (اسم المجموعة، [تعليمات SQL]) وبالترتيب الذي يحترم المفاتيح الأجنبية
# ==========================================================================
SAMPLE_DATA = [
    ('UA_FACULTY', [
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (1, 'Faculty of Informatics', 'Main Campus')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (2, 'Faculty of Engineering', 'North Campus')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (3, 'Faculty of Science', 'Main Campus')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (4, 'Faculty of Economics', 'City Center')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (5, 'Faculty of Languages', 'West Campus')",
    ]),
    ('UA_PERSON', [
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1001, 'Jood', 'Omar', 'Ibrahim', DATE '1977-11-27', 'Damascus - Street 10', '0974103220')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1002, 'Dalia', 'Karim', 'Kanaan', DATE '1980-09-01', 'Aleppo - Street 11', '0959829715')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1003, 'Omar', 'Majd', 'Darwish', DATE '1987-10-08', 'Homs - Street 12', '0918829601')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1004, 'Karim', 'Ziad', 'Qassem', DATE '1987-07-04', 'Latakia - Street 13', '0915818526')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1005, 'Rami', 'Fadi', 'Haddad', DATE '1985-03-19', 'Hama - Street 14', '0932145870')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2001, 'Yousef', 'Omar', 'Khoury', DATE '1963-04-13', 'Damascus - Street 10', '0923334298')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2002, 'Samer', 'Karim', 'Aziz', DATE '1961-10-01', 'Aleppo - Street 11', '0984324932')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2003, 'Wael', 'Majd', 'Youssef', DATE '1962-04-25', 'Homs - Street 12', '0935413626')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2004, 'Anas', 'Ziad', 'Saleh', DATE '1982-04-26', 'Latakia - Street 13', '0995724846')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2005, 'Lina', 'Nabil', 'Ibrahim', DATE '1974-06-17', 'Hama - Street 14', '0914111071')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2006, 'Noor', 'Omar', 'Kanaan', DATE '1963-09-07', 'Tartus - Street 15', '0937941104')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2007, 'Salma', 'Karim', 'Darwish', DATE '1967-10-02', 'Damascus - Street 16', '0925577982')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2008, 'Hiba', 'Majd', 'Qassem', DATE '1964-09-12', 'Aleppo - Street 17', '0921622603')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2009, 'Ahmad', 'Ziad', 'Khoury', DATE '1974-05-15', 'Homs - Street 18', '0987490478')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2010, 'Hassan', 'Nabil', 'Aziz', DATE '1983-06-17', 'Latakia - Street 19', '0969949500')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2011, 'Fadi', 'Omar', 'Youssef', DATE '1985-08-13', 'Hama - Street 20', '0919714921')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2012, 'Adnan', 'Karim', 'Saleh', DATE '1983-10-14', 'Tartus - Street 21', '0997884896')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3001, 'Ziad', 'Omar', 'Ibrahim', DATE '2000-06-28', 'Damascus - Street 10', '0992092954')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3002, 'Nabil', 'Karim', 'Kanaan', DATE '2001-06-08', 'Aleppo - Street 11', '0983009462')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3003, 'Maya', 'Majd', 'Darwish', DATE '2004-10-10', 'Homs - Street 12', '0931598691')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3004, 'Layla', 'Ziad', 'Qassem', DATE '2002-06-10', 'Latakia - Street 13', '0958458093')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3005, 'Rima', 'Nabil', 'Khoury', DATE '2000-09-05', 'Hama - Street 14', '0999468405')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3006, 'Roula', 'Omar', 'Aziz', DATE '2002-09-09', 'Tartus - Street 15', '0985695696')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3007, 'Khaled', 'Karim', 'Youssef', DATE '2005-03-01', 'Damascus - Street 16', '0957116121')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3008, 'Tariq', 'Majd', 'Saleh', DATE '2005-10-18', 'Aleppo - Street 17', '0989068829')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3009, 'Bassel', 'Ziad', 'Ibrahim', DATE '2004-09-19', 'Homs - Street 18', '0930639727')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3010, 'Maher', 'Nabil', 'Kanaan', DATE '2004-07-27', 'Latakia - Street 19', '0956083375')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3011, 'Sara', 'Omar', 'Darwish', DATE '2004-04-10', 'Hama - Street 20', '0988922356')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3012, 'Dina', 'Karim', 'Qassem', DATE '2000-09-19', 'Tartus - Street 21', '0964729142')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3013, 'Reem', 'Majd', 'Khoury', DATE '2005-01-07', 'Damascus - Street 22', '0937780015')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3014, 'Nada', 'Ziad', 'Aziz', DATE '2001-04-05', 'Aleppo - Street 23', '0994832858')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3015, 'Yara', 'Nabil', 'Youssef', DATE '2003-10-25', 'Homs - Street 24', '0930287503')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3016, 'Yousef', 'Omar', 'Saleh', DATE '2002-09-01', 'Latakia - Street 25', '0922681318')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3017, 'Samer', 'Karim', 'Ibrahim', DATE '2004-07-07', 'Hama - Street 26', '0929098258')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3018, 'Wael', 'Majd', 'Kanaan', DATE '2001-11-08', 'Tartus - Street 27', '0952289832')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3019, 'Anas', 'Ziad', 'Darwish', DATE '2002-11-05', 'Damascus - Street 28', '0994358612')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3020, 'Lina', 'Nabil', 'Qassem', DATE '2002-12-12', 'Aleppo - Street 29', '0930209223')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3021, 'Noor', 'Omar', 'Khoury', DATE '2003-04-20', 'Homs - Street 30', '0970505150')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3022, 'Salma', 'Karim', 'Aziz', DATE '2001-02-17', 'Latakia - Street 31', '0930566402')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3023, 'Hiba', 'Majd', 'Youssef', DATE '2001-11-14', 'Hama - Street 32', '0952321185')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3024, 'Ahmad', 'Ziad', 'Saleh', DATE '2005-11-21', 'Tartus - Street 33', '0988971509')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3025, 'Hassan', 'Nabil', 'Ibrahim', DATE '2004-04-01', 'Damascus - Street 34', '0957379714')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3026, 'Fadi', 'Omar', 'Kanaan', DATE '2005-12-17', 'Aleppo - Street 35', '0957957043')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3027, 'Adnan', 'Karim', 'Darwish', DATE '2002-09-16', 'Homs - Street 36', '0953749494')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3028, 'Ghassan', 'Majd', 'Qassem', DATE '2002-02-05', 'Latakia - Street 37', '0951280694')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3029, 'Rana', 'Ziad', 'Khoury', DATE '2005-09-15', 'Hama - Street 38', '0992811175')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3030, 'Hala', 'Nabil', 'Aziz', DATE '2003-10-20', 'Tartus - Street 39', '0966008999')",
    ]),
    ('UA_ADMIN_STAFF', [
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1001, 'Registrar', DATE '2010-09-01', 'jood.ibrahim.1001@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1002, 'Student Affairs Officer', DATE '2011-09-01', 'dalia.kanaan.1002@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1003, 'HR Officer', DATE '2012-09-01', 'omar.darwish.1003@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1004, 'Faculty Affairs Officer', DATE '2013-09-01', 'karim.qassem.1004@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1005, 'Exams Officer', DATE '2014-09-01', 'rami.haddad.1005@example.edu')",
    ]),
    ('UA_DEPT', [
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (1, 'Computer Science', 1, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (2, 'Information Technology', 1, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (3, 'Software Engineering', 2, 5)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (4, 'Network Engineering', 2, 5)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (5, 'Mathematics', 3, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (6, 'Physics', 3, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (7, 'Business Administration', 4, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (8, 'Accounting', 4, 4)",
    ]),
    ('UA_PROFESSOR', [
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2001, 1742.00, DATE '2005-09-01', 1, 1001, 'yousef.khoury.2001@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2002, 1944.00, DATE '2006-09-01', 2, 1002, 'samer.aziz.2002@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2003, 954.00, DATE '2007-09-01', 3, 1003, 'wael.youssef.2003@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2004, 1714.00, DATE '2008-09-01', 4, 1004, 'anas.saleh.2004@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2005, 2119.00, DATE '2009-09-01', 5, 1001, 'lina.ibrahim.2005@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2006, 1149.00, DATE '2010-09-01', 6, 1002, 'noor.kanaan.2006@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2007, 2506.00, DATE '2011-09-01', 7, 1003, 'salma.darwish.2007@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2008, 2100.00, DATE '2012-09-01', 8, 1004, 'hiba.qassem.2008@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2009, 1260.00, DATE '2013-09-01', 1, 1001, 'ahmad.khoury.2009@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2010, 1988.00, DATE '2014-09-01', 2, 1002, 'hassan.aziz.2010@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2011, 2450.00, DATE '2015-09-01', 3, 1003, 'fadi.youssef.2011@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2012, 2102.00, DATE '2016-09-01', 4, 1004, 'adnan.saleh.2012@example.edu')",
    ]),
    ('UA_LEARNER', [
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3001, 'ziad.ibrahim.3001@example.edu', DATE '2015-09-15', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3002, 'nabil.kanaan.3002@example.edu', DATE '2016-09-12', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3003, 'maya.darwish.3003@example.edu', DATE '2015-10-01', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3004, 'layla.qassem.3004@example.edu', DATE '2023-09-04', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3005, 'rima.khoury.3005@example.edu', DATE '2020-09-05', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3006, 'roula.aziz.3006@example.edu', DATE '2021-09-06', 6, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3007, 'khaled.youssef.3007@example.edu', DATE '2022-09-07', 7, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3008, 'tariq.saleh.3008@example.edu', DATE '2023-09-08', 8, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3009, 'bassel.ibrahim.3009@example.edu', DATE '2020-09-09', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3010, 'maher.kanaan.3010@example.edu', DATE '2021-09-10', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3011, 'sara.darwish.3011@example.edu', DATE '2022-09-11', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3012, 'dina.qassem.3012@example.edu', DATE '2023-09-12', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3013, 'reem.khoury.3013@example.edu', DATE '2020-09-13', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3014, 'nada.aziz.3014@example.edu', DATE '2021-09-14', 6, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3015, 'yara.youssef.3015@example.edu', DATE '2022-09-15', 7, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3016, 'yousef.saleh.3016@example.edu', DATE '2023-09-16', 8, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3017, 'samer.ibrahim.3017@example.edu', DATE '2020-09-17', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3018, 'wael.kanaan.3018@example.edu', DATE '2021-09-18', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3019, 'anas.darwish.3019@example.edu', DATE '2022-09-19', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3020, 'lina.qassem.3020@example.edu', DATE '2023-09-20', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3021, 'noor.khoury.3021@example.edu', DATE '2020-09-01', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3022, 'salma.aziz.3022@example.edu', DATE '2021-09-02', 6, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3023, 'hiba.youssef.3023@example.edu', DATE '2022-09-03', 7, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3024, 'ahmad.saleh.3024@example.edu', DATE '2023-09-04', 8, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3025, 'hassan.ibrahim.3025@example.edu', DATE '2020-09-05', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3026, 'fadi.kanaan.3026@example.edu', DATE '2021-09-06', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3027, 'adnan.darwish.3027@example.edu', DATE '2022-09-07', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3028, 'ghassan.qassem.3028@example.edu', DATE '2023-09-08', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3029, 'rana.khoury.3029@example.edu', DATE '2020-09-09', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3030, 'hala.aziz.3030@example.edu', DATE '2021-09-10', 6, 1002)",
    ]),
    ('UA_DEPT (تعيين رؤساء الأقسام)', [
        'UPDATE UA_DEPT SET chair_ref = 2001 WHERE dept_no = 1',
        'UPDATE UA_DEPT SET chair_ref = 2002 WHERE dept_no = 2',
        'UPDATE UA_DEPT SET chair_ref = 2003 WHERE dept_no = 3',
        'UPDATE UA_DEPT SET chair_ref = 2004 WHERE dept_no = 4',
        'UPDATE UA_DEPT SET chair_ref = 2005 WHERE dept_no = 5',
        'UPDATE UA_DEPT SET chair_ref = 2006 WHERE dept_no = 6',
        'UPDATE UA_DEPT SET chair_ref = 2007 WHERE dept_no = 7',
        'UPDATE UA_DEPT SET chair_ref = 2008 WHERE dept_no = 8',
    ]),
    ('UA_SUBJECT', [
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (101, 'Database Systems', 3, 'Database Systems - course description', 1)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (102, 'Data Structures', 4, 'Data Structures - course description', 1)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (103, 'Web Development', 3, 'Web Development - course description', 2)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (104, 'Information Security', 4, 'Information Security - course description', 2)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (105, 'Software Testing', 3, 'Software Testing - course description', 3)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (106, 'Requirements Engineering', 4, 'Requirements Engineering - course description', 3)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (107, 'Computer Networks', 3, 'Computer Networks - course description', 4)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (108, 'Network Security', 4, 'Network Security - course description', 4)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (109, 'Linear Algebra', 3, 'Linear Algebra - course description', 5)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (110, 'Probability and Statistics', 4, 'Probability and Statistics - course description', 5)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (111, 'Classical Mechanics', 3, 'Classical Mechanics - course description', 6)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (112, 'Electromagnetism', 4, 'Electromagnetism - course description', 6)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (113, 'Principles of Management', 3, 'Principles of Management - course description', 7)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (114, 'Marketing', 4, 'Marketing - course description', 7)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (115, 'Financial Accounting', 3, 'Financial Accounting - course description', 8)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (116, 'Cost Accounting', 4, 'Cost Accounting - course description', 8)",
    ]),
    ('UA_SUBJECT_REQ', [
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (102, 101)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (104, 103)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (106, 105)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (108, 107)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (110, 109)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (112, 111)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (114, 113)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (116, 115)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (106, 102)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (108, 104)',
    ]),
    ('UA_TERM', [
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (1, 'Fall', 2024)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (2, 'Spring', 2025)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (3, 'Summer', 2025)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (4, 'Fall', 2025)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (5, 'Spring', 2026)",
    ]),
    ('UA_TEACH_ASSIGN', [
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 101, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 101, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 101, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 102, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 102, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 103, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 103, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 103, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 104, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 104, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 105, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 105, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 105, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 106, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 106, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 107, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 107, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 108, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 108, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 110, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 110, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 110, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 111, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 111, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 111, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 112, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 112, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 113, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 113, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 113, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 114, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 114, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 115, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 115, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 115, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 116, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 116, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 116, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 101, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 101, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 102, 3)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 102, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 103, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 103, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 104, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 104, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 105, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 105, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 106, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 106, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2012, 107, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2012, 108, 4)',
    ]),
    ('UA_REGISTRATION', [
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5001, 3001, 101, 1, DATE '2024-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5002, 3001, 102, 2, DATE '2025-02-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5003, 3001, 102, 3, DATE '2025-06-20', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5004, 3001, 106, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5005, 3001, 110, 5, DATE '2026-02-10', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5006, 3001, 103, 4, DATE '2025-09-10', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5007, 3002, 103, 1, DATE '2024-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5008, 3002, 104, 2, DATE '2025-02-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5009, 3002, 109, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5010, 3003, 105, 1, DATE '2024-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5011, 3003, 106, 2, DATE '2025-02-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5012, 3003, 112, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5013, 3004, 107, 1, DATE '2024-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5014, 3004, 108, 2, DATE '2025-02-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5015, 3004, 115, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5016, 3004, 109, 5, DATE '2026-02-13', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5017, 3005, 109, 1, DATE '2024-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5018, 3005, 110, 2, DATE '2025-02-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5019, 3005, 102, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5020, 3006, 111, 1, DATE '2024-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5021, 3006, 112, 2, DATE '2025-02-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5022, 3006, 112, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5023, 3006, 105, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5024, 3007, 113, 1, DATE '2024-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5025, 3007, 114, 2, DATE '2025-02-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5026, 3007, 108, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5027, 3007, 109, 5, DATE '2026-02-16', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5028, 3008, 115, 1, DATE '2024-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5029, 3008, 116, 2, DATE '2025-02-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5030, 3008, 111, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5031, 3008, 101, 4, DATE '2025-09-17', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5032, 3009, 101, 1, DATE '2024-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5033, 3009, 102, 2, DATE '2025-02-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5034, 3009, 114, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5035, 3010, 103, 1, DATE '2024-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5036, 3010, 104, 2, DATE '2025-02-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5037, 3010, 101, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5038, 3010, 107, 5, DATE '2026-02-19', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5039, 3011, 105, 2, DATE '2025-02-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5040, 3011, 106, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5041, 3011, 106, 5, DATE '2026-02-10', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5042, 3011, 104, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5043, 3012, 107, 2, DATE '2025-02-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5044, 3012, 108, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5045, 3012, 109, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5046, 3013, 109, 2, DATE '2025-02-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5047, 3013, 110, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5048, 3013, 111, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5049, 3013, 106, 5, DATE '2026-02-12', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5050, 3014, 111, 2, DATE '2025-02-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5051, 3014, 112, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5052, 3014, 113, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5053, 3015, 113, 2, DATE '2025-02-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5054, 3015, 114, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5055, 3015, 116, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5056, 3015, 115, 4, DATE '2025-09-14', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5057, 3016, 115, 2, DATE '2025-02-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5058, 3016, 116, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5059, 3016, 116, 5, DATE '2026-02-15', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5060, 3016, 103, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5061, 3016, 105, 5, DATE '2026-02-15', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5062, 3017, 101, 2, DATE '2025-02-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5063, 3017, 102, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5064, 3017, 106, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5065, 3018, 103, 2, DATE '2025-02-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5066, 3018, 104, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5067, 3018, 109, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5068, 3019, 105, 2, DATE '2025-02-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5069, 3019, 106, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5070, 3019, 112, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5071, 3019, 104, 5, DATE '2026-02-18', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5072, 3020, 107, 2, DATE '2025-02-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5073, 3020, 108, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5074, 3020, 115, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5075, 3021, 109, 2, DATE '2025-02-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5076, 3021, 110, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5077, 3021, 110, 5, DATE '2026-02-10', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5078, 3021, 102, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5079, 3022, 111, 2, DATE '2025-02-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5080, 3022, 112, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5081, 3022, 105, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5082, 3022, 103, 5, DATE '2026-02-11', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5083, 3022, 113, 4, DATE '2025-09-11', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5084, 3023, 113, 2, DATE '2025-02-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5085, 3023, 114, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5086, 3023, 108, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5087, 3024, 115, 2, DATE '2025-02-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5088, 3024, 116, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5089, 3024, 111, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5090, 3025, 101, 2, DATE '2025-02-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5091, 3025, 102, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5092, 3025, 114, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5093, 3025, 103, 5, DATE '2026-02-14', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5094, 3026, 103, 2, DATE '2025-02-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5095, 3026, 104, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5096, 3026, 104, 5, DATE '2026-02-15', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5097, 3026, 101, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5098, 3027, 105, 2, DATE '2025-02-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5099, 3027, 106, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5100, 3027, 104, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5101, 3028, 107, 2, DATE '2025-02-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5102, 3028, 108, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5103, 3028, 109, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5104, 3028, 101, 5, DATE '2026-02-17', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5105, 3029, 109, 2, DATE '2025-02-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5106, 3029, 110, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5107, 3029, 111, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5108, 3029, 112, 4, DATE '2025-09-18', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5109, 3030, 111, 2, DATE '2025-02-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5110, 3030, 112, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5111, 3030, 113, 4, DATE '2025-09-19', 'COMPLETED')",
    ]),
    ('UA_COURSE_RESULT', [
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5001, 65.10, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5002, 34.30, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5003, 72.40, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5004, 83.70, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5007, 51.60, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5008, 88.80, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5009, 96.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5010, 87.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5011, 86.20, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5012, 91.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5013, 54.70, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5014, 63.80, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5015, 90.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5017, 64.10, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5018, 90.60, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5019, 82.40, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5020, 50.00, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5021, 34.50, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5022, 86.50, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5023, 52.90, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5024, 53.50, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5025, 58.60, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5026, 85.30, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5028, 85.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5029, 93.80, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5030, 82.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5032, 79.70, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5033, 94.00, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5034, 52.70, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5035, 67.70, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5036, 87.50, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5037, 49.10, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5039, 64.50, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5040, 35.40, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5042, 59.10, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5043, 60.20, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5044, 66.30, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5045, 88.80, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5046, 48.80, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5047, 52.80, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5048, 75.50, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5050, 86.30, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5051, 59.10, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5052, 83.40, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5053, 54.70, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5054, 64.60, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5055, 96.60, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5057, 67.30, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5058, 25.00, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5060, 65.90, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5062, 77.20, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5063, 69.80, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5064, 49.80, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5065, 80.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5066, 80.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5067, 92.50, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5068, 55.80, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5069, 48.00, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5070, 87.90, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5072, 86.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5073, 84.50, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5074, 91.70, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5075, 60.70, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5076, 33.20, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5078, 56.10, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5079, 60.80, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5080, 77.40, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5081, 87.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5084, 55.00, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5085, 88.90, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5086, 52.00, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5087, 70.60, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5088, 80.30, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5089, 63.50, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5090, 82.10, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5091, 92.80, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5092, 59.90, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5094, 49.10, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5095, 22.60, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5097, 64.20, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5098, 76.90, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5099, 80.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5100, 71.90, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5101, 87.70, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5102, 90.80, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5103, 57.60, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5105, 97.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5106, 67.50, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5107, 87.70, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5109, 89.20, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5110, 74.50, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5111, 83.80, 'B', 'Y')",
    ]),
    ('UA_TEST_KIND', [
        "INSERT INTO UA_TEST_KIND (kind_no, kind_title) VALUES (1, 'Midterm')",
        "INSERT INTO UA_TEST_KIND (kind_no, kind_title) VALUES (2, 'Practical')",
        "INSERT INTO UA_TEST_KIND (kind_no, kind_title) VALUES (3, 'Final')",
    ]),
    ('UA_TEST', [
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7001, 1, 101, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7002, 2, 101, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7003, 3, 101, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7004, 1, 102, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7005, 2, 102, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7006, 3, 102, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7007, 1, 102, 3, DATE '2025-07-20', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7008, 2, 102, 3, DATE '2025-08-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7009, 3, 102, 3, DATE '2025-08-25', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7010, 1, 106, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7011, 2, 106, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7012, 3, 106, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7013, 1, 103, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7014, 2, 103, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7015, 3, 103, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7016, 1, 104, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7017, 2, 104, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7018, 3, 104, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7019, 1, 109, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7020, 2, 109, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7021, 3, 109, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7022, 1, 105, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7023, 2, 105, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7024, 3, 105, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7025, 1, 106, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7026, 2, 106, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7027, 3, 106, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7028, 1, 112, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7029, 2, 112, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7030, 3, 112, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7031, 1, 107, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7032, 2, 107, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7033, 3, 107, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7034, 1, 108, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7035, 2, 108, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7036, 3, 108, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7037, 1, 115, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7038, 2, 115, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7039, 3, 115, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7040, 1, 109, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7041, 2, 109, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7042, 3, 109, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7043, 1, 110, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7044, 2, 110, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7045, 3, 110, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7046, 1, 102, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7047, 2, 102, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7048, 3, 102, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7049, 1, 111, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7050, 2, 111, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7051, 3, 111, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7052, 1, 112, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7053, 2, 112, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7054, 3, 112, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7055, 1, 105, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7056, 2, 105, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7057, 3, 105, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7058, 1, 113, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7059, 2, 113, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7060, 3, 113, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7061, 1, 114, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7062, 2, 114, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7063, 3, 114, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7064, 1, 108, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7065, 2, 108, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7066, 3, 108, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7067, 1, 115, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7068, 2, 115, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7069, 3, 115, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7070, 1, 116, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7071, 2, 116, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7072, 3, 116, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7073, 1, 111, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7074, 2, 111, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7075, 3, 111, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7076, 1, 114, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7077, 2, 114, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7078, 3, 114, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7079, 1, 101, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7080, 2, 101, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7081, 3, 101, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7082, 1, 105, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7083, 2, 105, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7084, 3, 105, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7085, 1, 104, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7086, 2, 104, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7087, 3, 104, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7088, 1, 107, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7089, 2, 107, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7090, 3, 107, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7091, 1, 109, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7092, 2, 109, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7093, 3, 109, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7094, 1, 110, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7095, 2, 110, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7096, 3, 110, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7097, 1, 111, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7098, 2, 111, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7099, 3, 111, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7100, 1, 113, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7101, 2, 113, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7102, 3, 113, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7103, 1, 113, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7104, 2, 113, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7105, 3, 113, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7106, 1, 116, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7107, 2, 116, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7108, 3, 116, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7109, 1, 115, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7110, 2, 115, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7111, 3, 115, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7112, 1, 103, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7113, 2, 103, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7114, 3, 103, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7115, 1, 101, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7116, 2, 101, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7117, 3, 101, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7118, 1, 103, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7119, 2, 103, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7120, 3, 103, 2, DATE '2025-06-12', 100.00, 120)",
    ]),
    ('UA_TEST_MARK', [
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7001, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7002, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7003, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7004, 34.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7005, 38.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7006, 33.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7007, 69.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7008, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7009, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7010, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7011, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7012, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7013, 48.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7014, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7015, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7016, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7017, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7018, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7019, 98.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7020, 97.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7021, 95.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7022, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7023, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7024, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7025, 78.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7026, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7027, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7028, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7029, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7030, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7031, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7032, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7033, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7034, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7035, 73.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7036, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7037, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7038, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7039, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7040, 72.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7041, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7042, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7043, 95.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7044, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7045, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7046, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7047, 85.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7048, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7049, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7050, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7051, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7052, 39.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7053, 44.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7054, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7028, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7029, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7030, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7055, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7056, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7057, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7058, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7059, 44.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7060, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7061, 64.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7062, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7063, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7064, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7065, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7066, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7067, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7068, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7069, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7070, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7071, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7072, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7073, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7074, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7075, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7001, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7002, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7003, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7004, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7005, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7006, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7076, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7077, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7078, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7013, 71.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7014, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7015, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7016, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7017, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7018, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7079, 53.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7080, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7081, 44.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7082, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7083, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7084, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7010, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7011, 35.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7012, 40.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7085, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7086, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7087, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7088, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7089, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7090, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7064, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7065, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7066, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7019, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7020, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7021, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7091, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7092, 49.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7093, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7094, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7095, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7096, 49.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7073, 73.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7074, 78.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7075, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7097, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7098, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7099, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7028, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7029, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7030, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7100, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7101, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7102, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7103, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7104, 53.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7105, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7076, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7077, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7078, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7106, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7107, 100.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7108, 98.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7109, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7110, 69.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7111, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7106, 24.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7107, 19.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7108, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7112, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7113, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7114, 71.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7115, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7116, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7117, 72.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7046, 72.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7047, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7048, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7010, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7011, 49.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7012, 47.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7118, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7119, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7120, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7085, 78.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7086, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7087, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7019, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7020, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7021, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7082, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7083, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7084, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7010, 47.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7011, 42.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7012, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7028, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7029, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7030, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7088, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7089, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7090, 85.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7064, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7065, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7066, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7037, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7038, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7039, 98.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7091, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7092, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7093, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7094, 27.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7095, 38.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7096, 35.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7046, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7047, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7048, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7097, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7098, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7099, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7028, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7029, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7030, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7055, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7056, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7057, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7103, 47.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7104, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7105, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7076, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7077, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7078, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7064, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7065, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7066, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7109, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7110, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7111, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7106, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7107, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7108, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7073, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7074, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7075, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7115, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7116, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7117, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7046, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7047, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7048, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7076, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7077, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7078, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7118, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7119, 48.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7120, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7085, 20.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7086, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7087, 22.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7079, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7080, 64.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7081, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7082, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7083, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7084, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7010, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7011, 85.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7012, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7085, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7086, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7087, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7088, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7089, 96.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7090, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7064, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7065, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7066, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7019, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7020, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7021, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7091, 99.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7092, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7093, 100.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7094, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7095, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7096, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7073, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7074, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7075, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7097, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7098, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7099, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7028, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7029, 74.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7030, 69.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7100, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7101, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7102, 88.00)',
    ]),
    ('UA_PROF_TRANSFER', [
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (1, 2009, 1, 2, DATE '2026-01-15', 1002)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (2, 2010, 2, 3, DATE '2026-02-01', 1001)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (3, 2011, 3, 4, DATE '2026-02-20', 1003)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (4, 2012, 4, 1, DATE '2026-03-10', 1004)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (5, 2009, 2, 3, DATE '2026-03-25', 1005)",
    ]),
    ('UA_PROFESSOR (تطبيق نقل الأساتذة)', [
        'UPDATE UA_PROFESSOR SET dept_ref = 2 WHERE prof_no = 2009',
        'UPDATE UA_PROFESSOR SET dept_ref = 3 WHERE prof_no = 2010',
        'UPDATE UA_PROFESSOR SET dept_ref = 4 WHERE prof_no = 2011',
        'UPDATE UA_PROFESSOR SET dept_ref = 1 WHERE prof_no = 2012',
        'UPDATE UA_PROFESSOR SET dept_ref = 3 WHERE prof_no = 2009',
    ]),
]

# ==========================================================================
#  المنظار: جميع الطلاب الذين لديهم علامة نهائية في 2025 مرتبين تنازلياً
# ==========================================================================
VIEW_SQL = f"""CREATE OR REPLACE VIEW {VIEW_NAME} AS
SELECT p.first_name || ' ' || p.second_name || ' ' || p.last_name AS student_name,
       s.subj_title   AS course_name,
       r.final_mark   AS final_mark,
       r.grade_letter AS grade_letter
  FROM UA_COURSE_RESULT r
  JOIN UA_REGISTRATION g ON g.reg_no     = r.reg_ref
  JOIN UA_LEARNER      l ON l.learner_no = g.learner_ref
  JOIN UA_PERSON       p ON p.person_no  = l.learner_no
  JOIN UA_SUBJECT      s ON s.subj_no    = g.subj_ref
  JOIN UA_TERM         t ON t.term_no    = g.term_ref
 WHERE t.term_year = 2025
 ORDER BY r.final_mark DESC"""

VIEW_SELECT = (f"SELECT student_name, course_name, final_mark, grade_letter "
               f"FROM {VIEW_NAME} ORDER BY final_mark DESC, student_name")

# ==========================================================================
#  القادح: منع إدخال امتحان بتاريخ أقدم من تاريخ اليوم
# ==========================================================================
TRIGGER_SQL = f"""CREATE OR REPLACE TRIGGER {TRIGGER_NAME}
BEFORE INSERT ON UA_TEST
FOR EACH ROW
BEGIN
  IF :NEW.test_dt < TRUNC(SYSDATE) THEN
    RAISE_APPLICATION_ERROR(-20001,
      'Invalid exam date ' || TO_CHAR(:NEW.test_dt, 'YYYY-MM-DD') ||
      ': it is earlier than the current date ' ||
      TO_CHAR(SYSDATE, 'YYYY-MM-DD') || '. Insert rejected.');
  END IF;
END;"""


# ==========================================================================
#  ألوان وخطوط إضافية للتصميم الجديد
# ==========================================================================
SIDEBAR_SIDE = "right"        # "right" للواجهة العربية، أو "left" إن فضّلت اليسار
SB_BG = "#12263F"
SB_HOVER = "#193553"
SB_ACTIVE = "#1F4468"
SB_FG = "#C8D6E5"
SB_FG_ACTIVE = "#FFFFFF"
SB_MUTED = "#8FA6BE"

FONT_NAV = ("Tahoma", 11)
FONT_NAV_BOLD = ("Tahoma", 11, "bold")
FONT_ICON = ("Segoe UI Symbol", 13)
FONT_PAGE_TITLE = ("Tahoma", 17, "bold")
FONT_SMALL = ("Tahoma", 9)
FONT_STAT = ("Tahoma", 26, "bold")

# ==========================================================================
#  أسماء عربية للجداول والحقول (يرى المستخدم اسم الحقل وليس نوعه)
# ==========================================================================
TABLE_LABELS = {
    "UA_PERSON": "الأشخاص",
    "UA_ADMIN_STAFF": "الموظفون الإداريون",
    "UA_FACULTY": "الكليات",
    "UA_DEPT": "الأقسام",
    "UA_PROFESSOR": "أعضاء الهيئة التدريسية",
    "UA_LEARNER": "الطلاب",
    "UA_SUBJECT": "المقررات",
    "UA_SUBJECT_REQ": "المتطلبات السابقة للمقررات",
    "UA_TERM": "الفصول الدراسية",
    "UA_TEACH_ASSIGN": "تدريس المقررات",
    "UA_REGISTRATION": "تسجيل الطلاب في المقررات",
    "UA_COURSE_RESULT": "النتائج النهائية",
    "UA_TEST_KIND": "أنواع الامتحانات",
    "UA_TEST": "الامتحانات",
    "UA_TEST_MARK": "علامات الامتحانات",
    "UA_PROF_TRANSFER": "نقل أعضاء الهيئة بين الأقسام",
}

COLUMN_LABELS = {
    "PERSON_NO": "الرقم الجامعي",
    "FIRST_NAME": "الاسم الأول",
    "SECOND_NAME": "الاسم الثاني",
    "LAST_NAME": "الكنية",
    "BIRTH_DT": "تاريخ الميلاد",
    "HOME_ADDR": "العنوان",
    "PHONE_NO": "رقم الهاتف",
    "ACC_STATUS": "حالة الحساب",
    "ACC_STATUS_DT": "تاريخ تغيير الحالة",
    "ACC_STATUS_REASON": "سبب تغيير الحالة",
    "ACC_STATUS_BY": "رقم الموظف المعتمد للحالة",
    "STAFF_NO": "رقم الموظف",
    "JOB_TITLE": "المسمى الوظيفي",
    "HIRE_DT": "تاريخ التعيين",
    "EMAIL": "البريد الإلكتروني",
    "FAC_NO": "رقم الكلية",
    "FAC_TITLE": "اسم الكلية",
    "FAC_PLACE": "موقع الكلية",
    "DEPT_NO": "رقم القسم",
    "DEPT_TITLE": "اسم القسم",
    "FAC_REF": "رقم الكلية",
    "CHAIR_REF": "رقم رئيس القسم",
    "STUDY_YEARS": "عدد سنوات الدراسة",
    "PROF_NO": "رقم عضو الهيئة التدريسية",
    "MONTHLY_PAY": "الراتب الشهري",
    "DEPT_REF": "رقم القسم",
    "HIRED_BY": "رقم الموظف المعيِّن",
    "LEARNER_NO": "الرقم الجامعي للطالب",
    "ENROLL_DT": "تاريخ التسجيل في الجامعة",
    "ADMITTED_BY": "رقم الموظف القابل للطالب",
    "SUBJ_NO": "رقم المقرر",
    "SUBJ_TITLE": "اسم المقرر",
    "CREDIT_HRS": "الساعات المعتمدة",
    "SUBJ_DESC": "وصف المقرر",
    "SUBJ_REF": "رقم المقرر",
    "REQ_REF": "رقم المقرر السابق (المتطلب)",
    "TERM_NO": "رقم الفصل",
    "TERM_TITLE": "اسم الفصل",
    "TERM_YEAR": "السنة الدراسية",
    "PROF_REF": "رقم عضو الهيئة التدريسية",
    "TERM_REF": "رقم الفصل",
    "REG_NO": "رقم التسجيل",
    "LEARNER_REF": "رقم الطالب",
    "REG_DT": "تاريخ التسجيل",
    "REG_STATE": "حالة التسجيل",
    "REG_REF": "رقم التسجيل",
    "FINAL_MARK": "العلامة النهائية",
    "GRADE_LETTER": "التقدير",
    "PASS_FLAG": "نتيجة المقرر",
    "KIND_NO": "رقم نوع الامتحان",
    "KIND_TITLE": "نوع الامتحان",
    "TEST_NO": "رقم الامتحان",
    "KIND_REF": "رقم نوع الامتحان",
    "TEST_DT": "تاريخ الامتحان",
    "MAX_MARK": "الدرجة العظمى",
    "DURATION_MIN": "مدة الامتحان (دقيقة)",
    "TEST_REF": "رقم الامتحان",
    "MARK": "العلامة",
    "TRANSFER_NO": "رقم عملية النقل",
    "FROM_DEPT": "رقم القسم المنقول منه",
    "TO_DEPT": "رقم القسم المنقول إليه",
    "TRANSFER_DT": "تاريخ النقل",
    "APPROVED_BY": "رقم الموظف المعتمد",
}

# حقول ذات خيارات ثابتة: (القيمة المخزنة, النص الظاهر)
CHOICES = {
    "ACC_STATUS": [("ACTIVE", "فعّال"), ("SUSPENDED", "موقوف"),
                   ("DISMISSED", "مفصول"), ("WITHDRAWN", "منسحب")],
    "REG_STATE": [("ENROLLED", "مسجّل"), ("COMPLETED", "مكتمل"),
                  ("WITHDRAWN", "منسحب")],
    "PASS_FLAG": [("Y", "ناجح"), ("N", "راسب")],
}

FRIENDLY_ERRORS = {
    1: "القيمة مكررة: يوجد سجل بنفس المفتاح أو بنفس القيمة الفريدة.",
    1400: "يوجد حقل إلزامي فارغ.",
    1407: "يوجد حقل إلزامي فارغ.",
    1438: "الرقم المدخل أكبر من الدقة المسموحة للحقل.",
    1017: "اسم المستخدم أو كلمة المرور غير صحيحة.",
    942: "الجدول غير موجود. أنشئ الجداول أولاً من صفحة «الجداول والقيود».",
    2290: "القيمة المدخلة لا تحقق شرط القيد المعرّف على الجدول.",
    2291: "القيمة المرتبطة غير موجودة في الجدول الأب (مفتاح أجنبي غير صحيح).",
    2292: "لا يمكن الحذف لأن السجل مرتبط بسجلات في جداول أخرى.",
    12541: "تعذّر الوصول إلى الخادم. تحقق من العنوان والمنفذ ومن تشغيل مستمع الاتصال.",
    12899: "القيمة المدخلة أطول من الحد المسموح للحقل.",
}


def col_label(name):
    return COLUMN_LABELS.get(name.upper(), name)


def choice_to_text(col, code):
    for c, t in CHOICES.get(col.upper(), []):
        if c == code:
            return t
    return code


def choice_to_code(col, text):
    for c, t in CHOICES.get(col.upper(), []):
        if t == text:
            return c
    return text


# ==========================================================================
#  دوال مساعدة
# ==========================================================================
def format_db_error(exc):
    """رسالة خطأ مقروءة: شرح عربي مختصر ثم نص Oracle الأصلي."""
    if isinstance(exc, oracledb.DatabaseError) and exc.args:
        err = exc.args[0]
        msg = str(getattr(err, "message", err))
        lines = [ln for ln in msg.splitlines()
                 if ln.strip() and "ORA-06512" not in ln]
        raw = "\n".join(lines) if lines else msg
        friendly = FRIENDLY_ERRORS.get(getattr(err, "code", 0))
        if friendly is None and ("DPY-6005" in msg or "DPY-4" in msg):
            friendly = "تعذّر الاتصال بالخادم. تحقق من عنوان الخادم ومن تشغيل قاعدة البيانات."
        return f"{friendly}\n\n{raw}" if friendly else raw
    return str(exc)


def oracle_code(exc):
    if isinstance(exc, oracledb.DatabaseError) and exc.args:
        return getattr(exc.args[0], "code", 0)
    return 0


def convert_value(text, data_type):
    """تحويل نص الحقل إلى النوع المناسب لـ Oracle."""
    t = text.strip()
    if t == "":
        return None
    dt = data_type.upper()
    if dt.startswith("DATE") or dt.startswith("TIMESTAMP"):
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y/%m/%d"):
            try:
                return datetime.strptime(t, fmt)
            except ValueError:
                continue
        raise ValueError(f"صيغة التاريخ غير صحيحة «{t}». اكتبه هكذا: 2025-09-01")
    if dt == "NUMBER":
        try:
            return int(t)
        except ValueError:
            try:
                return float(t)
            except ValueError:
                raise ValueError(f"القيمة «{t}» ليست رقماً صحيحاً")
    return t


def fmt_cell(v):
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def display_value(col, v):
    """القيمة كما تظهر في الجداول (الخيارات الثابتة تُعرض بالعربية)."""
    if col.upper() in CHOICES and v is not None:
        return choice_to_text(col, v)
    return fmt_cell(v)


def make_text(parent, height=8, mono=True, wrap="none"):
    """Text مع شريطي تمرير داخل Frame. يعيد (frame, text)."""
    frame = ttk.Frame(parent)
    txt = tk.Text(frame, height=height, wrap=wrap, relief="flat", bd=0,
                  font=FONT_MONO if mono else FONT_UI, bg="white", fg=CLR_TEXT,
                  padx=8, pady=6)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
    hsb = ttk.Scrollbar(frame, orient="horizontal", command=txt.xview)
    txt.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    txt.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, txt


def make_tree(parent, columns, headings=None, widths=None):
    """Treeview مع شريطي تمرير داخل Frame. يعيد (frame, tree)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    tree.tag_configure("odd", background=CLR_ROW_ALT)
    tree.tag_configure("even", background="white")
    for i, c in enumerate(columns):
        tree.heading(c, text=(headings[i] if headings else c))
        tree.column(c, width=(widths[i] if widths else 110), anchor="center")
    return frame, tree


def fill_tree(tree, columns, rows, headings=None, widths=None):
    """تعبئة Treeview. rows: قوائم نصوص جاهزة للعرض.
    عرض كل عمود يناسب عنوانه ومحتواه، وإن زادت الأعمدة عن النافذة يظهر شريط التمرير الأفقي."""
    tree.delete(*tree.get_children())
    tree["columns"] = columns
    total = 0
    sample = rows[:200]
    for i, c in enumerate(columns):
        head = headings[i] if headings else c
        if widths:
            w = widths[i]
        else:
            longest = max([len(str(r[i])) for r in sample] + [0])
            w = max(len(str(head)) * 12 + 36, longest * 9 + 28, 90)
            w = min(w, 340)
        total += w
        tree.heading(c, text=head)
        tree.column(c, width=w, minwidth=70, anchor="center", stretch=False)
    if total < 950:                       # أعمدة قليلة: وزّعها على كامل العرض
        for c in columns:
            tree.column(c, stretch=True)
    for n, row in enumerate(rows):
        tree.insert("", "end", iid=str(n), values=list(row),
                    tags=("odd" if n % 2 else "even",))


def card(parent, **kw):
    """بطاقة بيضاء بحدّ خفيف."""
    return tk.Frame(parent, bg="white", highlightbackground="#D5DEE8",
                    highlightthickness=1, **kw)


# ==========================================================================
#  مخطط أعمدة أفقي بسيط (مرسوم على Canvas دون مكتبات إضافية)
# ==========================================================================
class BarChart(tk.Canvas):
    def __init__(self, parent, title, color, height=240):
        super().__init__(parent, bg="white", highlightthickness=0, height=height)
        self.title = title
        self.color = color
        self.data = []
        self.bind("<Configure>", lambda e: self.redraw())

    def set_data(self, data):
        self.data = list(data)
        self.redraw()

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60:
            return
        self.create_text(w - 14, 14, text=self.title, anchor="ne", font=FONT_BOLD,
                         fill=CLR_HEADER)
        if not self.data:
            self.create_text(w / 2, h / 2, text="لا توجد بيانات", fill="#8896A5",
                             font=FONT_UI)
            return
        top, bottom = 46, h - 10
        n = len(self.data)
        row_h = min(34.0, (bottom - top) / n)
        label_w = int(min(150, w * 0.42))
        x_end = w - 14 - label_w - 8             # بداية الأعمدة من اليمين
        span = max(x_end - 46, 20)
        peak = max(v for _, v in self.data) or 1
        for i, (lab, val) in enumerate(self.data):
            y = top + i * row_h
            length = span * (val / peak)
            self.create_rectangle(x_end - length, y + 4, x_end, y + row_h - 5,
                                  fill=self.color, outline="")
            text = str(lab)
            if len(text) > 22:
                text = text[:21] + "…"
            self.create_text(w - 14, y + row_h / 2, text=text, anchor="e",
                             font=("Tahoma", 9), fill=CLR_TEXT)
            self.create_text(x_end - length - 6, y + row_h / 2, text=fmt_cell(val),
                             anchor="e", font=("Tahoma", 9, "bold"), fill=CLR_HEADER)


# ==========================================================================
#  مؤشر الاتصال: الجزء العربي والجزء الإنجليزي في عنصرين منفصلين
#  حتى لا تنعكس الكلمات المختلطة
# ==========================================================================
class ConnIndicator(tk.Frame):
    def __init__(self, parent, bg, ok_fg, bad_fg, font):
        super().__init__(parent, bg=bg)
        self.ok_fg, self.bad_fg = ok_fg, bad_fg
        self.dot = tk.Label(self, text="●", bg=bg, fg=bad_fg, font=font)
        self.dot.pack(side="right")
        self.ar = tk.Label(self, text="غير متصل", bg=bg, fg=bad_fg, font=font)
        self.ar.pack(side="right", padx=(4, 8))
        self.en = tk.Label(self, text="", bg=bg, fg=ok_fg, font=font)
        self.en.pack(side="right")

    def set(self, ok, detail=""):
        color = self.ok_fg if ok else self.bad_fg
        self.dot.config(fg=color)
        self.ar.config(text="متصل" if ok else "غير متصل", fg=color)
        self.en.config(text=detail if ok else "", fg=color)


# ==========================================================================
#  نافذة إضافة / تعديل سجل (حقول بأسماء مفهومة)
# ==========================================================================
class RecordDialog(tk.Toplevel):
    def __init__(self, app, table, meta, initial, on_save):
        super().__init__(app)
        self.app = app
        self.table = table
        self.cols, self.pk = meta
        self.mode = "add" if initial is None else "edit"
        self.on_save = on_save
        self.vars = {}
        self.configure(bg=CLR_BG)
        verb = "إضافة سجل جديد" if self.mode == "add" else "تعديل السجل"
        self.title(f"{verb} - {TABLE_LABELS.get(table, table)}")
        self.transient(app)
        self.resizable(False, False)

        head = tk.Frame(self, bg=CLR_HEADER)
        head.pack(fill="x")
        tk.Label(head, text=f"{verb}  |  {TABLE_LABELS.get(table, table)}",
                 font=FONT_BOLD, bg=CLR_HEADER, fg="white", anchor="e",
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self, bg=CLR_BG)
        body.pack(padx=16, pady=12)
        per_row = 2 if len(self.cols) > 5 else 1
        defaulted = DEFAULTED_COLUMNS.get(table, [])
        self.first_widget = None

        for i, (name, dtype, nullable) in enumerate(self.cols):
            r, c = divmod(i, per_row)
            block = tk.Frame(body, bg=CLR_BG)
            block.grid(row=r, column=per_row - 1 - c, padx=10, pady=5, sticky="ne")
            required = nullable == "N" and name not in defaulted
            tk.Label(block, text=col_label(name) + (" *" if required else ""),
                     bg=CLR_BG, font=FONT_BOLD, anchor="e").pack(fill="x")
            var = tk.StringVar()
            if name in CHOICES:
                w = ttk.Combobox(block, textvariable=var, state="readonly", width=32,
                                 values=[t for _, t in CHOICES[name]], justify="right")
            else:
                w = ttk.Entry(block, textvariable=var, width=35, justify="right")
            w.pack(fill="x")
            hint = ""
            if dtype.upper().startswith("DATE"):
                hint = "مثال: 2025-09-01"
            elif self.mode == "add" and name in defaulted:
                hint = "اتركه فارغاً لاستخدام القيمة الافتراضية"
            if hint:
                tk.Label(block, text=hint, bg=CLR_BG, fg="#7A8896", font=("Tahoma", 8),
                         anchor="e").pack(fill="x")
            self.vars[name] = var
            if self.mode == "edit":
                v = initial.get(name)
                if name in CHOICES and v is not None:
                    var.set(choice_to_text(name, v))
                else:
                    var.set(fmt_cell(v))
                if name in self.pk:
                    w.state(["disabled"])
            if self.first_widget is None and not (self.mode == "edit" and name in self.pk):
                self.first_widget = w

        btns = tk.Frame(self, bg=CLR_BG)
        btns.pack(fill="x", padx=16, pady=(0, 14))
        ttk.Button(btns, text="حفظ", style="Accent.TButton",
                   command=self._save).pack(side="right", padx=4)
        ttk.Button(btns, text="إلغاء", command=self.destroy).pack(side="right", padx=4)

        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_width()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.wait_visibility()
        self.grab_set()
        if self.first_widget is not None:
            self.first_widget.focus_set()

    def collect(self):
        """قراءة القيم والتحقق منها. يعيد dict (اسم الحقل -> القيمة) أو None."""
        defaulted = DEFAULTED_COLUMNS.get(self.table, [])
        out = {}
        for name, dtype, nullable in self.cols:
            raw = self.vars[name].get().strip()
            if name in CHOICES and raw:
                raw = choice_to_code(name, raw)
            if raw == "":
                if self.mode == "add" and name in defaulted:
                    continue                       # يأخذ Oracle القيمة الافتراضية
                if nullable == "N":
                    messagebox.showerror("بيانات ناقصة",
                                         f"الحقل «{col_label(name)}» إلزامي.", parent=self)
                    return None
                out[name] = None
                continue
            try:
                out[name] = convert_value(raw, dtype)
            except ValueError as e:
                messagebox.showerror("بيانات غير صحيحة",
                                     f"الحقل «{col_label(name)}»:\n{e}", parent=self)
                return None
        return out

    def _save(self):
        vals = self.collect()
        if vals is not None:
            self.on_save(vals, self)


# ==========================================================================
#  التطبيق الرئيسي
# ==========================================================================
class EduProApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("EduPro  |  نظام شؤون الجامعة")
        self.geometry("1280x800")
        self.minsize(1080, 700)
        self.configure(bg=CLR_BG)

        self.creds = None
        self._q = queue.Queue()
        self.meta = {}               # table -> (columns, pk_columns)
        self.data_cols = []
        self.data_rows = []
        self.data_shown = {}         # iid -> الصف الخام
        self.last_test_no = None
        self.pages = {}
        self.nav = {}
        self.page_titles = {}
        self.sub_items = {}
        self.current_tbl = None

        self._setup_style()
        self._build_layout()
        self.show_page("settings")
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.after(100, self._poll_queue)

    def _on_wheel(self, e):
        """تمرير بعجلة الماوس للقائمة الفرعية أو للصفحة الرئيسية."""
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        step = -1 if e.delta > 0 else 1
        while w is not None:
            if w is getattr(self, "menu_canvas", None):
                w.yview_scroll(step, "units")
                return
            if w is getattr(self, "home_canvas", None):
                w.yview_scroll(step, "units")
                return
            if isinstance(w, (ttk.Treeview, tk.Text)):
                return
            w = getattr(w, "master", None)

    # ------------------------------------------------------------------
    #  الأنماط
    # ------------------------------------------------------------------
    def _setup_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(".", font=FONT_UI, background=CLR_BG, foreground=CLR_TEXT)
        st.configure("TFrame", background=CLR_BG)
        st.configure("TLabel", background=CLR_BG, foreground=CLR_TEXT)
        st.configure("TPanedwindow", background=CLR_BG)
        st.configure("Card.TLabelframe", background=CLR_BG, bordercolor="#C9D5E1")
        st.configure("Card.TLabelframe.Label", background=CLR_BG,
                     foreground=CLR_HEADER, font=FONT_BOLD)
        st.configure("TButton", font=FONT_UI, padding=(12, 6))
        st.configure("Accent.TButton", font=FONT_BOLD, padding=(14, 7),
                     background=CLR_ACCENT, foreground="white", borderwidth=0)
        st.map("Accent.TButton",
               background=[("active", CLR_ACCENT_DARK), ("disabled", "#9DB4C2")])
        st.configure("Danger.TButton", font=FONT_BOLD, padding=(14, 7),
                     background=CLR_ERR, foreground="white", borderwidth=0)
        st.map("Danger.TButton", background=[("active", "#8C1D18")])
        st.configure("Treeview", rowheight=28, font=FONT_UI,
                     background="white", fieldbackground="white", borderwidth=0)
        st.configure("Treeview.Heading", font=FONT_BOLD, background=CLR_HEADER,
                     foreground="white", padding=7)
        st.map("Treeview.Heading", background=[("active", CLR_ACCENT_DARK)])
        st.map("Treeview", background=[("selected", CLR_ACCENT)],
               foreground=[("selected", "white")])
        st.configure("TEntry", padding=5)
        st.configure("TCombobox", padding=5)

    # ------------------------------------------------------------------
    #  الهيكل: قائمة جانبية + منطقة المحتوى + شريط الحالة
    # ------------------------------------------------------------------
    def _build_layout(self):
        content_side = "left" if SIDEBAR_SIDE == "right" else "right"
        self.sidebar = tk.Frame(self, bg=SB_BG, width=250)
        self.sidebar.pack(side=SIDEBAR_SIDE, fill="y")
        self.sidebar.pack_propagate(False)

        main = tk.Frame(self, bg=CLR_BG)
        main.pack(side=content_side, fill="both", expand=True)

        # شريط الحالة
        bar = tk.Frame(main, bg="#DCE6F0")
        bar.pack(side="bottom", fill="x")
        self.lbl_status = tk.Label(bar, text="جاهز.", anchor="e", bg="#DCE6F0",
                                   fg=CLR_TEXT, font=FONT_UI)
        self.lbl_status.pack(side="right", padx=14, pady=5)
        self.bar_conn = ConnIndicator(bar, "#DCE6F0", CLR_OK, CLR_ERR, FONT_BOLD)
        self.bar_conn.pack(side="left", padx=14, pady=3)

        self.content = tk.Frame(main, bg=CLR_BG)
        self.content.pack(fill="both", expand=True)

        self._build_sidebar()
        self._build_page_home()
        self._build_page_setup()
        self._build_page_data()
        self._build_page_view()
        self._build_page_trigger()
        self._build_page_settings()

    def _build_sidebar(self):
        logo = tk.Frame(self.sidebar, bg=SB_BG)
        logo.pack(fill="x", pady=(22, 18), padx=18)
        tk.Label(logo, text="EduPro", font=("Tahoma", 22, "bold"), bg=SB_BG,
                 fg="white", anchor="e").pack(fill="x")
        tk.Label(logo, text="نظام إدارة شؤون الجامعة", font=FONT_SMALL, bg=SB_BG,
                 fg=SB_MUTED, anchor="e").pack(fill="x")
        tk.Frame(self.sidebar, bg="#24405F", height=1).pack(fill="x", padx=14, pady=(0, 10))

        items = [
            ("home", "⌂", "الرئيسية"),
            ("setup", "▤", "الجداول والقيود"),
            ("data", "☷", "إدارة البيانات"),
            ("view", "★", "نتائج 2025 (المنظار)"),
            ("trigger", "⚑", "اختبار القادح"),
        ]
        for key, icon, text in items:
            if key == "data":
                self._nav_item(self.sidebar, key, icon, text,
                               command=self.toggle_data_menu, arrow=True)
                self._build_data_menu()
            else:
                self._nav_item(self.sidebar, key, icon, text)

        tk.Frame(self.sidebar, bg=SB_BG).pack(fill="both", expand=True)

        # حالة الاتصال + الإعدادات في الأسفل
        tk.Frame(self.sidebar, bg="#24405F", height=1).pack(fill="x", padx=14)
        self.sb_conn = ConnIndicator(self.sidebar, SB_BG, "#7EE2A8", "#FF9A92", FONT_SMALL)
        self.sb_conn.pack(fill="x", padx=20, pady=(10, 2))
        self._nav_item(self.sidebar, "settings", "⚙", "الإعدادات")
        tk.Frame(self.sidebar, bg=SB_BG, height=10).pack()

    def _nav_item(self, parent, key, icon, text, command=None, arrow=False):
        row = tk.Frame(parent, bg=SB_BG, cursor="hand2")
        row.pack(fill="x", pady=1)
        bar = tk.Frame(row, bg=SB_BG, width=4)
        bar.pack(side="right", fill="y")
        ic = tk.Label(row, text=icon, font=FONT_ICON, bg=SB_BG, fg=SB_FG, width=3)
        ic.pack(side="right", pady=11)
        tx = tk.Label(row, text=text, font=FONT_NAV, bg=SB_BG, fg=SB_FG, anchor="e")
        tx.pack(side="right", fill="x", expand=True, padx=(10, 4))
        arr = None
        if arrow:
            arr = tk.Label(row, text="▸", font=FONT_SMALL, bg=SB_BG, fg=SB_MUTED)
            arr.pack(side="left", padx=(14, 0))
        self.nav[key] = {"row": row, "bar": bar, "icon": ic, "text": tx, "arrow": arr}
        action = command if command else (lambda k=key: self.show_page(k))

        def enter(_e):
            if self.current_page != key:
                self._paint_nav(key, SB_HOVER, SB_FG_ACTIVE, SB_BG)

        def leave(_e):
            if self.current_page != key:
                self._paint_nav(key, SB_BG, SB_FG, SB_BG)

        for w in [row, ic, tx] + ([arr] if arr else []):
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
            w.bind("<Button-1>", lambda _e, f=action: f())

    # ---------- القائمة الفرعية لإدارة البيانات (أزرار الجداول) ----------
    data_menu_open = False

    def _build_data_menu(self):
        self.data_menu = tk.Frame(self.sidebar, bg=SB_BG)
        cv = tk.Canvas(self.data_menu, bg=SB_BG, highlightthickness=0, height=250)
        sb = ttk.Scrollbar(self.data_menu, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        inner = tk.Frame(cv, bg=SB_BG)
        win = cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        sb.pack(side="left", fill="y")
        cv.pack(side="right", fill="both", expand=True)

        self.menu_canvas = cv

        for t in TABLES:
            lbl = tk.Label(inner, text=TABLE_LABELS[t], font=("Tahoma", 10), bg=SB_BG,
                           fg=SB_FG, anchor="e", padx=(34), pady=6, cursor="hand2")
            lbl.pack(fill="x")
            self.sub_items[t] = lbl
            lbl.bind("<Enter>", lambda e, tb=t: self._paint_sub(tb, hover=True))
            lbl.bind("<Leave>", lambda e, tb=t: self._paint_sub(tb))
            lbl.bind("<Button-1>", lambda e, tb=t: self.select_table(tb))

    def _paint_sub(self, t, hover=False):
        lbl = self.sub_items[t]
        if t == self.current_tbl:
            lbl.config(bg=SB_ACTIVE, fg=SB_FG_ACTIVE, font=("Tahoma", 10, "bold"))
        elif hover:
            lbl.config(bg=SB_HOVER, fg=SB_FG_ACTIVE, font=("Tahoma", 10))
        else:
            lbl.config(bg=SB_BG, fg=SB_FG, font=("Tahoma", 10))

    def toggle_data_menu(self):
        arrow = self.nav["data"]["arrow"]
        if self.data_menu_open:
            self.data_menu.pack_forget()
            self.data_menu_open = False
            arrow.config(text="▸")
        else:
            self.data_menu.pack(fill="x", after=self.nav["data"]["row"])
            self.data_menu_open = True
            arrow.config(text="▾")
            self.show_page("data")

    def select_table(self, t):
        if not self.require_connection():
            return
        self.current_tbl = t
        self.data_cols, self.data_rows, self.data_shown = [], [], {}
        self.tree_data.delete(*self.tree_data.get_children())
        self.v_search.set("")
        self.page_titles["data"].config(text=TABLE_LABELS[t])
        for tb in self.sub_items:
            self._paint_sub(tb)
        self.show_page("data")
        self.data_refresh()

    current_page = None

    def _paint_nav(self, key, bg, fg, bar_color):
        n = self.nav[key]
        n["row"].config(bg=bg)
        n["icon"].config(bg=bg, fg=fg)
        n["text"].config(bg=bg, fg=fg)
        n["bar"].config(bg=bar_color)
        if n.get("arrow"):
            n["arrow"].config(bg=bg)

    def show_page(self, key):
        for p in self.pages.values():
            p.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.current_page = key
        for k in self.nav:
            if k == key:
                self._paint_nav(k, SB_ACTIVE, SB_FG_ACTIVE, "#4FC3E8")
                self.nav[k]["text"].config(font=FONT_NAV_BOLD)
            else:
                self._paint_nav(k, SB_BG, SB_FG, SB_BG)
                self.nav[k]["text"].config(font=FONT_NAV)
        if key == "home" and self.creds:
            self.home_refresh()

    def _page(self, key, title, subtitle):
        page = tk.Frame(self.content, bg=CLR_BG)
        head = tk.Frame(page, bg=CLR_BG)
        head.pack(fill="x", padx=26, pady=(20, 10))
        lbl_title = tk.Label(head, text=title, font=FONT_PAGE_TITLE, bg=CLR_BG,
                             fg=CLR_HEADER, anchor="e")
        lbl_title.pack(fill="x")
        self.page_titles[key] = lbl_title
        tk.Label(head, text=subtitle, font=FONT_SMALL, bg=CLR_BG, fg="#6B7C8C",
                 anchor="e").pack(fill="x")
        body = tk.Frame(page, bg=CLR_BG)
        body.pack(fill="both", expand=True, padx=26, pady=(0, 16))
        self.pages[key] = page
        return body

    # ------------------------------------------------------------------
    #  الخيوط الخلفية
    # ------------------------------------------------------------------
    def set_status(self, msg, kind="info"):
        color = {"info": CLR_TEXT, "ok": CLR_OK, "err": CLR_ERR,
                 "warn": CLR_WARN}.get(kind, CLR_TEXT)
        self.lbl_status.config(text=msg, fg=color)

    def run_bg(self, work, done, busy="جارٍ التنفيذ...", on_error=None):
        """تنفيذ work() في خيط منفصل ثم done(result) في خيط الواجهة.
        on_error(exc) تعيد True لمنع ظهور نافذة الخطأ."""
        self.set_status(busy, "warn")
        self.config(cursor="watch")

        def target():
            try:
                self._q.put((done, work(), None, on_error))
            except Exception as exc:  # noqa
                self._q.put((done, None, exc, on_error))

        threading.Thread(target=target, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                done, result, exc, on_error = self._q.get_nowait()
                self.config(cursor="")
                if exc is not None:
                    msg = format_db_error(exc)
                    self.set_status("فشلت العملية: " + msg.splitlines()[0], "err")
                    handled = on_error(exc) if on_error else False
                    if not handled:
                        messagebox.showerror("خطأ", msg)
                else:
                    try:
                        done(result)
                    except Exception as e:  # noqa
                        self.set_status("خطأ في عرض النتيجة: " + str(e), "err")
                        messagebox.showerror("خطأ", str(e))
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def open_conn(self):
        if not self.creds:
            raise RuntimeError("لا يوجد اتصال بقاعدة البيانات. افتح «الإعدادات» واتصل أولاً.")
        user, pwd, dsn = self.creds
        return oracledb.connect(user=user, password=pwd, dsn=dsn)

    def require_connection(self):
        if not self.creds:
            messagebox.showwarning("تنبيه", "اتصل بقاعدة البيانات أولاً من صفحة «الإعدادات».")
            self.show_page("settings")
            return False
        return True

    # ==================================================================
    #  الصفحة: الإعدادات (الاتصال)
    # ==================================================================
    def _build_page_settings(self):
        body = self._page("settings", "الإعدادات",
                          "إعدادات الاتصال بقاعدة البيانات")
        c = card(body)
        c.pack(anchor="ne", fill="x")
        inner = tk.Frame(c, bg="white")
        inner.pack(fill="x", padx=26, pady=22)

        self.v_user = tk.StringVar(value=DB_USER)
        self.v_pass = tk.StringVar(value=DB_PASSWORD)
        self.v_dsn = tk.StringVar(value=DB_DSN)

        def field(label, var, show=None, hint="", example=""):
            tk.Label(inner, text=label, bg="white", font=FONT_BOLD, anchor="e").pack(fill="x")
            e = ttk.Entry(inner, textvariable=var, width=60, justify="right",
                          show=show if show else "")
            e.pack(fill="x", pady=(2, 0))
            if hint:
                tk.Label(inner, text=hint, bg="white", fg="#7A8896", font=FONT_SMALL,
                         anchor="e").pack(fill="x", pady=(2, 0))
            if example:
                tk.Label(inner, text=example, bg="white", fg="#7A8896",
                         font=("Consolas", 9), anchor="e").pack(fill="x")
            tk.Frame(inner, bg="white", height=12).pack()

        field("اسم المستخدم (المخطط)", self.v_user,
              hint="اسم المستخدم في قاعدة البيانات، مثل:", example="system")
        field("كلمة المرور", self.v_pass, show="*")
        field("عنوان الخادم", self.v_dsn,
              hint="الصيغة: المضيف ثم المنفذ ثم اسم الخدمة، مثل:",
              example="localhost:1521/orcl")

        btns = tk.Frame(inner, bg="white")
        btns.pack(fill="x", pady=(6, 0))
        self.btn_connect = ttk.Button(btns, text="اتصال", style="Accent.TButton",
                                      command=self.on_connect)
        self.btn_connect.pack(side="right", padx=4)
        self.btn_disconnect = ttk.Button(btns, text="قطع الاتصال",
                                         command=self.on_disconnect)
        self.btn_disconnect.pack(side="right", padx=4)
        self.set_conn = ConnIndicator(inner, "white", CLR_OK, CLR_ERR, FONT_BOLD)
        self.set_conn.pack(anchor="e", pady=(14, 0))

    def set_connected(self, ok, text=""):
        for ind in (self.sb_conn, self.bar_conn, self.set_conn):
            ind.set(ok, text)

    def on_connect(self):
        user, pwd, dsn = (self.v_user.get().strip(), self.v_pass.get(),
                          self.v_dsn.get().strip())
        if not user or not dsn:
            messagebox.showwarning("تنبيه", "أدخل اسم المستخدم وعنوان الخادم.")
            return
        self.btn_connect.state(["disabled"])

        def work():
            conn = oracledb.connect(user=user, password=pwd, dsn=dsn)
            try:
                cur = conn.cursor()
                cur.execute("SELECT USER, SYS_CONTEXT('USERENV','DB_NAME') FROM dual")
                return cur.fetchone()
            finally:
                conn.close()

        def done(res):
            self.btn_connect.state(["!disabled"])
            self.creds = (user, pwd, dsn)
            self.meta.clear()
            self.set_connected(True, f"{res[0]} @ {res[1]}")
            self.set_status("تم الاتصال بقاعدة البيانات بنجاح.", "ok")
            self.show_page("home")

        def on_error(_exc):
            self.btn_connect.state(["!disabled"])
            return False

        self.run_bg(work, done, "جارٍ الاتصال...", on_error)

    def on_disconnect(self):
        self.creds = None
        self.meta.clear()
        self.set_connected(False)
        self.set_status("تم قطع الاتصال.", "warn")

    # ==================================================================
    #  الصفحة: الرئيسية (لوحة المعلومات)
    # ==================================================================
    def _build_page_home(self):
        outer = self._page("home", "الرئيسية", "تقارير وإحصاءات جاهزة عن بيانات الجامعة")
        cv = tk.Canvas(outer, bg=CLR_BG, highlightthickness=0)
        vs = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=vs.set)
        vs.pack(side="left", fill="y")
        cv.pack(side="right", fill="both", expand=True)
        body = tk.Frame(cv, bg=CLR_BG)
        win = cv.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        self.home_canvas = cv

        # --- بطاقات الأرقام ---
        row = tk.Frame(body, bg=CLR_BG)
        row.pack(fill="x", padx=2)
        self.stat_labels = {}
        stats = [("learners", "الطلاب"), ("profs", "أعضاء الهيئة"),
                 ("subjects", "المقررات"), ("regs", "التسجيلات"),
                 ("tests", "الامتحانات"), ("avg", "متوسط العلامات"),
                 ("pass", "نسبة النجاح")]
        for key, title in stats:
            c = card(row)
            c.pack(side="right", fill="both", expand=True, padx=4)
            tk.Frame(c, bg=CLR_ACCENT, height=4).pack(fill="x")
            lbl = tk.Label(c, text="-", font=("Tahoma", 22, "bold"), bg="white",
                           fg=CLR_HEADER)
            lbl.pack(pady=(12, 0))
            tk.Label(c, text=title, font=FONT_BOLD, bg="white",
                     fg="#6B7C8C").pack(pady=(0, 12))
            self.stat_labels[key] = lbl

        def panel(parent, col):
            c = card(parent)
            c.grid(row=0, column=col, sticky="nsew", padx=4)
            parent.columnconfigure(col, weight=1, uniform="g")
            return c

        # --- صف المخططات ---
        g1 = tk.Frame(body, bg=CLR_BG)
        g1.pack(fill="x", pady=(14, 0), padx=2)
        self.ch_dept = BarChart(panel(g1, 2), "عدد الطلاب في كل قسم", "#2A7F9E")
        self.ch_dept.pack(fill="both", expand=True)
        self.ch_grade = BarChart(panel(g1, 1), "توزيع التقديرات النهائية", "#3E9B6B")
        self.ch_grade.pack(fill="both", expand=True)
        self.ch_state = BarChart(panel(g1, 0), "حالات التسجيل في المقررات", "#C98A2B")
        self.ch_state.pack(fill="both", expand=True)

        # --- صف المخطط والجداول ---
        g2 = tk.Frame(body, bg=CLR_BG)
        g2.pack(fill="x", pady=(14, 0), padx=2)
        self.ch_term = BarChart(panel(g2, 2), "عدد التسجيلات في كل فصل", "#7A63B8")
        self.ch_term.pack(fill="both", expand=True)

        def table_panel(col, title, cols, heads, widths):
            c = panel(g2, col)
            tk.Label(c, text=title, font=FONT_BOLD, bg="white", fg=CLR_HEADER,
                     anchor="e").pack(fill="x", padx=14, pady=(10, 4))
            f, tree = make_tree(c, cols, heads, widths)
            tree.configure(height=6)
            f.pack(fill="both", expand=True, padx=6, pady=(0, 8))
            return tree, (cols, heads, widths)

        self.tree_top, self.meta_top = table_panel(
            1, "أعلى 5 علامات نهائية في 2025", ("n", "c", "m"),
            ("الطالب", "المقرر", "العلامة"), (110, 130, 60))
        self.tree_avg, self.meta_avg = table_panel(
            0, "متوسط العلامات حسب المقرر", ("c", "a", "k"),
            ("المقرر", "المتوسط", "الطلاب"), (140, 70, 60))

        foot = tk.Frame(body, bg=CLR_BG)
        foot.pack(fill="x", pady=12, padx=4)
        ttk.Button(foot, text="تحديث التقارير", style="Accent.TButton",
                   command=self.home_refresh).pack(side="right")
        self.lbl_home_time = tk.Label(foot, text="", bg=CLR_BG, fg="#6B7C8C",
                                      font=FONT_SMALL)
        self.lbl_home_time.pack(side="right", padx=12)

    def home_refresh(self):
        if not self.creds:
            return
        q_counts = (
            "SELECT (SELECT COUNT(*) FROM UA_LEARNER), (SELECT COUNT(*) FROM UA_PROFESSOR), "
            "(SELECT COUNT(*) FROM UA_SUBJECT), (SELECT COUNT(*) FROM UA_REGISTRATION), "
            "(SELECT COUNT(*) FROM UA_TEST), "
            "(SELECT ROUND(AVG(final_mark), 1) FROM UA_COURSE_RESULT), "
            "(SELECT ROUND(100 * SUM(CASE WHEN pass_flag = 'Y' THEN 1 ELSE 0 END) "
            "/ NULLIF(COUNT(*), 0), 1) FROM UA_COURSE_RESULT) FROM dual")
        q_dept = ("SELECT d.dept_title, COUNT(l.learner_no) FROM UA_DEPT d "
                  "LEFT JOIN UA_LEARNER l ON l.dept_ref = d.dept_no "
                  "GROUP BY d.dept_title ORDER BY 2 DESC, 1")
        q_grade = ("SELECT NVL(grade_letter, '-'), COUNT(*) FROM UA_COURSE_RESULT "
                   "GROUP BY grade_letter ORDER BY grade_letter")
        q_state = ("SELECT reg_state, COUNT(*) FROM UA_REGISTRATION "
                   "GROUP BY reg_state ORDER BY 2 DESC")
        q_term = ("SELECT t.term_title || ' ' || t.term_year, COUNT(g.reg_no) FROM UA_TERM t "
                  "LEFT JOIN UA_REGISTRATION g ON g.term_ref = t.term_no "
                  "GROUP BY t.term_no, t.term_title, t.term_year "
                  "ORDER BY t.term_year, t.term_no")
        q_top = ("SELECT p.first_name || ' ' || p.last_name, s.subj_title, r.final_mark "
                 "FROM UA_COURSE_RESULT r "
                 "JOIN UA_REGISTRATION g ON g.reg_no = r.reg_ref "
                 "JOIN UA_LEARNER l ON l.learner_no = g.learner_ref "
                 "JOIN UA_PERSON p ON p.person_no = l.learner_no "
                 "JOIN UA_SUBJECT s ON s.subj_no = g.subj_ref "
                 "JOIN UA_TERM t ON t.term_no = g.term_ref "
                 "WHERE t.term_year = 2025 "
                 "ORDER BY r.final_mark DESC, 1 FETCH FIRST 5 ROWS ONLY")
        q_avg = ("SELECT s.subj_title, ROUND(AVG(r.final_mark), 1), COUNT(*) "
                 "FROM UA_COURSE_RESULT r "
                 "JOIN UA_REGISTRATION g ON g.reg_no = r.reg_ref "
                 "JOIN UA_SUBJECT s ON s.subj_no = g.subj_ref "
                 "GROUP BY s.subj_title ORDER BY 2 DESC, 1 FETCH FIRST 6 ROWS ONLY")

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                out = {}
                cur.execute(q_counts)
                out["counts"] = cur.fetchone()
                for key, q in (("dept", q_dept), ("grade", q_grade), ("state", q_state),
                               ("term", q_term), ("top", q_top), ("avg", q_avg)):
                    cur.execute(q)
                    out[key] = cur.fetchall()
                return out
            finally:
                conn.close()

        def done(res):
            keys = ("learners", "profs", "subjects", "regs", "tests", "avg", "pass")
            for key, v in zip(keys, res["counts"]):
                if v is None:
                    txt = "-"
                elif key == "pass":
                    txt = f"{fmt_cell(v)}%"
                else:
                    txt = fmt_cell(v)
                self.stat_labels[key].config(text=txt)
            self.ch_dept.set_data(res["dept"][:7])
            self.ch_grade.set_data(res["grade"])
            self.ch_state.set_data([(choice_to_text("REG_STATE", a), b)
                                    for a, b in res["state"]])
            self.ch_term.set_data(res["term"][-7:])
            for tree, meta, key in ((self.tree_top, self.meta_top, "top"),
                                    (self.tree_avg, self.meta_avg, "avg")):
                cols, heads, widths = meta
                fill_tree(tree, cols, [[fmt_cell(v) for v in r] for r in res[key]],
                          heads, widths)
            self.lbl_home_time.config(
                text=f"آخر تحديث: {datetime.now():%Y-%m-%d %H:%M}")
            self.set_status("تم تحديث التقارير والإحصاءات.", "ok")

        def on_error(_exc):
            for lbl in self.stat_labels.values():
                lbl.config(text="-")
            for ch in (self.ch_dept, self.ch_grade, self.ch_state, self.ch_term):
                ch.set_data([])
            self.set_status("الجداول غير موجودة بعد: أنشئها من «الجداول والقيود».", "warn")
            return True

        self.run_bg(work, done, "جارٍ تحديث التقارير...", on_error)

    # ==================================================================
    #  الصفحة: الجداول والقيود
    # ==================================================================
    def _build_page_setup(self):
        body = self._page("setup", "الجداول والقيود",
                          "Python إنشاء جداول قاعدة البيانات والمفاتيح والقيود من ")
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="إنشاء كل الجداول والقيود", style="Accent.TButton",
                   command=self.ddl_create_all).pack(side="right", padx=4)
        ttk.Button(bar, text="إدخال البيانات التجريبية", style="Accent.TButton",
                   command=self.ddl_insert_sample).pack(side="right", padx=4)
        ttk.Button(bar, text="التحقق من عدد الجداول",
                   command=self.ddl_verify).pack(side="right", padx=4)
        ttk.Button(bar, text="حذف كل الجداول", style="Danger.TButton",
                   command=self.ddl_drop_all).pack(side="right", padx=4)

        pan = ttk.PanedWindow(body, orient="vertical")
        pan.pack(fill="both", expand=True)
        box1 = ttk.LabelFrame(pan, text="تعليمات الإنشاء التي سينفذها البرنامج",
                              style="Card.TLabelframe", padding=6)
        f1, self.txt_ddl = make_text(box1, height=12)
        f1.pack(fill="both", expand=True)
        self.txt_ddl.insert("1.0", ";\n\n".join(s.strip().rstrip(";") for _, s in DDL_STATEMENTS).strip() + ";")
        self.txt_ddl.config(state="disabled")
        pan.add(box1, weight=3)

        box2 = ttk.LabelFrame(pan, text="سجل التنفيذ", style="Card.TLabelframe", padding=6)
        f2, self.txt_ddl_log = make_text(box2, height=8)
        f2.pack(fill="both", expand=True)
        self.txt_ddl_log.tag_configure("ok", foreground=CLR_OK)
        self.txt_ddl_log.tag_configure("skip", foreground=CLR_WARN)
        self.txt_ddl_log.tag_configure("err", foreground=CLR_ERR)
        pan.add(box2, weight=2)

    def _log(self, txt_widget, lines):
        txt_widget.config(state="normal")
        for tag, line in lines:
            txt_widget.insert("end", line + "\n", tag)
        txt_widget.see("end")
        txt_widget.config(state="disabled")

    def _clear_log(self, txt_widget):
        txt_widget.config(state="normal")
        txt_widget.delete("1.0", "end")
        txt_widget.config(state="disabled")

    def ddl_create_all(self):
        if not self.require_connection():
            return
        self._clear_log(self.txt_ddl_log)

        def work():
            out = []
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                for label, sql in DDL_STATEMENTS:
                    try:
                        cur.execute(sql)
                        out.append(("ok", f"[OK]       {label}"))
                    except oracledb.DatabaseError as e:
                        if oracle_code(e) in ALREADY_EXISTS_CODES:
                            out.append(("skip", f"[EXISTS]   {label}"))
                        else:
                            out.append(("err", f"[ERROR]    {label}  ->  "
                                               f"{format_db_error(e).splitlines()[-1]}"))
            finally:
                conn.close()
            return out

        def done(out):
            self.meta.clear()
            self._log(self.txt_ddl_log, out)
            errs = sum(1 for k, _ in out if k == "err")
            if errs:
                self.set_status(f"انتهى الإنشاء مع {errs} أخطاء. راجع السجل.", "err")
                messagebox.showwarning("إنشاء الجداول", f"انتهى التنفيذ مع {errs} أخطاء.")
            else:
                self.set_status("تم إنشاء الجداول والقيود بنجاح.", "ok")
                messagebox.showinfo("إنشاء الجداول", "تم إنشاء الجداول والقيود بنجاح.")

        self.run_bg(work, done, "جارٍ إنشاء الجداول...")

    def ddl_insert_sample(self):
        """إدخال البيانات التجريبية (من SAMPLE_DATA) داخل معاملة واحدة."""
        if not self.require_connection():
            return
        total = sum(len(items) for _, items in SAMPLE_DATA)
        if not messagebox.askyesno(
                "إدخال البيانات التجريبية",
                f"سيتم تنفيذ {total} تعليمة (إدخال وتعديل) على الجداول.\n"
                "يجب أن تكون الجداول منشأة مسبقاً.\n\nهل تريد المتابعة؟"):
            return
        self._clear_log(self.txt_ddl_log)

        def work():
            out = []
            conn = self.open_conn()
            trigger_disabled = False
            failed = False
            try:
                cur = conn.cursor()
                # القادح يرفض الامتحانات ذات التواريخ القديمة، فنعطّله مؤقتاً
                try:
                    cur.execute(f"ALTER TRIGGER {TRIGGER_NAME} DISABLE")
                    trigger_disabled = True
                    out.append(("skip", f"[INFO]     تم تعطيل القادح {TRIGGER_NAME} مؤقتاً"))
                except oracledb.DatabaseError:
                    pass  # القادح غير موجود بعد
                for label, items in SAMPLE_DATA:
                    ok = dup = 0
                    err_msg = None
                    for stmt in items:
                        try:
                            cur.execute(stmt)
                            ok += 1
                        except oracledb.DatabaseError as e:
                            code = oracle_code(e)
                            if code == 1:            # ORA-00001: السجل موجود مسبقاً
                                dup += 1
                            else:
                                err_msg = format_db_error(e).splitlines()[-1]
                                if code == 942:
                                    err_msg = "الجدول غير موجود - أنشئ الجداول أولاً"
                                break
                    if err_msg:
                        failed = True
                        out.append(("err", f"[ERROR]    {label}  ->  {err_msg}"))
                        break
                    extra = f"  (موجود مسبقاً: {dup})" if dup else ""
                    out.append(("skip" if dup and not ok else "ok",
                                f"[OK]       {label}: {ok} تعليمة{extra}"))
                if failed:
                    conn.rollback()
                    out.append(("err", "تم التراجع عن كل التعديلات (لم يُحفظ شيء)."))
                else:
                    conn.commit()
            finally:
                if trigger_disabled:
                    try:
                        conn.cursor().execute(f"ALTER TRIGGER {TRIGGER_NAME} ENABLE")
                        out.append(("skip", f"[INFO]     تمت إعادة تفعيل القادح {TRIGGER_NAME}"))
                    except oracledb.DatabaseError as e:
                        out.append(("err", "تعذّرت إعادة تفعيل القادح: "
                                           + format_db_error(e).splitlines()[-1]))
                conn.close()
            return out, failed

        def done(res):
            out, failed = res
            self.meta.clear()
            self._log(self.txt_ddl_log, out)
            if failed:
                self.set_status("فشل إدخال البيانات التجريبية. راجع السجل.", "err")
                messagebox.showerror("البيانات التجريبية",
                                     "فشل الإدخال وتم التراجع. راجع سجل التنفيذ.")
            else:
                self.set_status("تم إدخال البيانات التجريبية بنجاح.", "ok")
                messagebox.showinfo("البيانات التجريبية", "تم إدخال البيانات التجريبية بنجاح.")

        self.run_bg(work, done, "جارٍ إدخال البيانات التجريبية...")

    def ddl_verify(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(r"SELECT table_name FROM user_tables "
                            r"WHERE table_name LIKE 'UA\_%' ESCAPE '\' ORDER BY table_name")
                return [r[0] for r in cur.fetchall()]
            finally:
                conn.close()

        def done(names):
            self._clear_log(self.txt_ddl_log)
            self._log(self.txt_ddl_log,
                      [("ok", f"عدد الجداول الموجودة: {len(names)} من 16")] +
                      [("ok", "  - " + n) for n in names])
            self.set_status(f"عدد الجداول: {len(names)} من 16",
                            "ok" if len(names) == 16 else "warn")

        self.run_bg(work, done, "جارٍ التحقق...")

    def ddl_drop_all(self):
        if not self.require_connection():
            return
        if not messagebox.askyesno(
                "تأكيد الحذف",
                "سيتم حذف جميع جداول النظام وبياناتها نهائياً.\nهل أنت متأكد؟"):
            return
        self._clear_log(self.txt_ddl_log)

        def work():
            out = []
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                try:
                    cur.execute(f"DROP VIEW {VIEW_NAME}")
                    out.append(("ok", f"[OK]       DROP VIEW {VIEW_NAME}"))
                except oracledb.DatabaseError:
                    pass
                for t in DROP_ORDER:
                    try:
                        cur.execute(f"DROP TABLE {t} CASCADE CONSTRAINTS")
                        out.append(("ok", f"[OK]       DROP TABLE {t}"))
                    except oracledb.DatabaseError as e:
                        if oracle_code(e) == 942:
                            out.append(("skip", f"[MISSING]  {t}"))
                        else:
                            out.append(("err", f"[ERROR]    {t} -> "
                                               f"{format_db_error(e).splitlines()[-1]}"))
            finally:
                conn.close()
            return out

        def done(out):
            self.meta.clear()
            self._log(self.txt_ddl_log, out)
            self.set_status("تم حذف الجداول.", "ok")

        self.run_bg(work, done, "جارٍ حذف الجداول...")

    # ==================================================================
    #  الصفحة: إدارة البيانات (CRUD كامل)
    # ==================================================================
    def _build_page_data(self):
        body = self._page("data", "إدارة البيانات",
                          "عرض السجلات وإضافتها وتعديلها وحذفها")
        tool = card(body)
        tool.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(tool, bg="white")
        inner.pack(fill="x", padx=14, pady=10)

        ttk.Button(inner, text="إضافة", style="Accent.TButton",
                   command=self.data_add).pack(side="right", padx=4)
        ttk.Button(inner, text="تعديل", command=self.data_edit).pack(side="right", padx=4)
        ttk.Button(inner, text="حذف", style="Danger.TButton",
                   command=self.data_delete).pack(side="right", padx=4)
        ttk.Button(inner, text="إدخال دفعة", command=self.data_batch).pack(side="right", padx=4)
        ttk.Button(inner, text="تحديث", command=self.data_refresh).pack(side="right", padx=4)

        self.v_search = tk.StringVar()
        self.v_search.trace_add("write", lambda *a: self._data_populate())
        ttk.Entry(inner, textvariable=self.v_search, width=24, justify="right").pack(
            side="left", padx=4)
        tk.Label(inner, text="بحث:", bg="white", font=FONT_BOLD).pack(side="left")

        tc = card(body)
        tc.pack(fill="both", expand=True)
        f, self.tree_data = make_tree(tc, ("c",))
        f.pack(fill="both", expand=True, padx=2, pady=2)
        self.tree_data.bind("<Double-1>", lambda e: self.data_edit())

        self.lbl_data_count = tk.Label(body, text="اختر الجدول من قائمة «إدارة البيانات» في الشريط الجانبي.", bg=CLR_BG,
                                       fg=CLR_ACCENT_DARK, font=FONT_BOLD, anchor="e")
        self.lbl_data_count.pack(fill="x", pady=(6, 0))

    def current_table(self):
        return self.current_tbl

    @staticmethod
    def _fetch_meta(cur, table):
        cur.execute("SELECT column_name, data_type, nullable FROM user_tab_columns "
                    "WHERE table_name = :t ORDER BY column_id", t=table)
        cols = cur.fetchall()
        cur.execute("SELECT cc.column_name FROM user_constraints c "
                    "JOIN user_cons_columns cc ON cc.constraint_name = c.constraint_name "
                    "WHERE c.constraint_type = 'P' AND c.table_name = :t "
                    "ORDER BY cc.position", t=table)
        pk = [r[0] for r in cur.fetchall()]
        return cols, pk

    def data_refresh(self):
        if not self.require_connection():
            return
        table = self.current_table()
        if not table:
            messagebox.showinfo("تنبيه", "اختر الجدول من قائمة «إدارة البيانات» في الشريط الجانبي.")
            return

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                meta = self._fetch_meta(cur, table)
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                total = cur.fetchone()[0]
                cur.execute(f"SELECT * FROM {table} FETCH FIRST 1000 ROWS ONLY")
                cols = [d[0] for d in cur.description]
                return meta, total, cols, cur.fetchall()
            finally:
                conn.close()

        def done(res):
            if table != self.current_table():
                return
            meta, total, cols, rows = res
            self.meta[table] = meta
            self.data_cols = cols
            self.data_rows = rows
            self.data_total = total
            self._data_populate()
            self.set_status(f"تم عرض «{TABLE_LABELS[table]}».", "ok")

        self.run_bg(work, done, "جارٍ قراءة الجدول...")

    data_total = 0

    def _data_populate(self):
        if not self.data_cols:
            return
        needle = self.v_search.get().strip().lower()
        headings = [col_label(c) for c in self.data_cols]
        shown, display = {}, []
        for raw in self.data_rows:
            cells = [display_value(c, v) for c, v in zip(self.data_cols, raw)]
            if needle and not any(needle in x.lower() for x in cells):
                continue
            shown[str(len(display))] = raw
            display.append(cells)
        self.data_shown = shown
        fill_tree(self.tree_data, tuple(self.data_cols), display, headings)
        self.lbl_data_count.config(
            text=f"إجمالي السجلات: {self.data_total}   |   المعروض: {len(display)}")

    def _selected_raw(self):
        sel = self.tree_data.selection()
        if not sel:
            messagebox.showinfo("تنبيه", "حدد سجلاً من الجدول أولاً.")
            return None
        return self.data_shown.get(sel[0])

    def _ready_meta(self):
        table = self.current_table()
        meta = self.meta.get(table) if table else None
        if not meta:
            messagebox.showinfo("تنبيه", "اختر الجدول من قائمة «إدارة البيانات» في الشريط الجانبي أولاً.")
            return None, None
        return table, meta

    # ---------- إضافة ----------
    def data_add(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        RecordDialog(self, table, meta, None,
                     lambda vals, dlg: self._data_insert(table, vals, dlg))

    def _data_insert(self, table, vals, dlg):
        names = list(vals)
        params = [vals[n] for n in names]
        sql = (f"INSERT INTO {table} ({', '.join(names)}) "
               f"VALUES ({', '.join(':' + str(i + 1) for i in range(len(names)))})")

        def work():
            conn = self.open_conn()
            try:
                conn.cursor().execute(sql, params)
                conn.commit()
            finally:
                conn.close()
            return True

        def done(_):
            dlg.destroy()
            self.set_status("تمت إضافة السجل بنجاح.", "ok")
            self.data_refresh()

        self.run_bg(work, done, "جارٍ الحفظ...")

    # ---------- تعديل ----------
    def data_edit(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        raw = self._selected_raw()
        if raw is None:
            return
        cols, pk = meta
        if all(c[0] in pk for c in cols):
            messagebox.showinfo("تنبيه", "جميع حقول هذا الجدول مفاتيح، لا يمكن تعديلها. "
                                         "احذف السجل وأضف غيره.")
            return
        initial = dict(zip(self.data_cols, raw))
        old_pk = [initial[p] for p in pk]
        RecordDialog(self, table, meta, initial,
                     lambda vals, dlg: self._data_update(table, pk, old_pk, vals, dlg))

    def _data_update(self, table, pk, old_pk, vals, dlg):
        set_cols = [c for c in vals if c not in pk]
        params = [vals[c] for c in set_cols] + list(old_pk)
        sets = ", ".join(f"{c} = :{i + 1}" for i, c in enumerate(set_cols))
        where = " AND ".join(f"{p} = :{len(set_cols) + i + 1}" for i, p in enumerate(pk))
        sql = f"UPDATE {table} SET {sets} WHERE {where}"

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(sql, params)
                n = cur.rowcount
                conn.commit()
                return n
            finally:
                conn.close()

        def done(n):
            dlg.destroy()
            self.set_status(f"تم تعديل السجل ({n}).", "ok")
            self.data_refresh()

        self.run_bg(work, done, "جارٍ حفظ التعديل...")

    # ---------- حذف ----------
    def data_delete(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        raw = self._selected_raw()
        if raw is None:
            return
        cols, pk = meta
        if not pk:
            messagebox.showinfo("تنبيه", "لا يوجد مفتاح أساسي لتحديد السجل.")
            return
        row = dict(zip(self.data_cols, raw))
        old_pk = [row[p] for p in pk]
        summary = "  |  ".join(f"{col_label(p)}: {fmt_cell(row[p])}" for p in pk)
        if not messagebox.askyesno("تأكيد الحذف",
                                   f"هل تريد حذف هذا السجل نهائياً؟\n\n{summary}"):
            return
        where = " AND ".join(f"{p} = :{i + 1}" for i, p in enumerate(pk))
        sql = f"DELETE FROM {table} WHERE {where}"

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(sql, old_pk)
                n = cur.rowcount
                conn.commit()
                return n
            finally:
                conn.close()

        def done(n):
            self.set_status(f"تم حذف السجل ({n}).", "ok")
            self.data_refresh()

        self.run_bg(work, done, "جارٍ الحذف...")

    # ---------- إدخال دفعة ----------
    def data_batch(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        skip = DEFAULTED_COLUMNS.get(table, [])
        bcols = [c for c in meta[0] if c[0] not in skip]

        dlg = tk.Toplevel(self)
        dlg.title(f"إدخال دفعة - {TABLE_LABELS[table]}")
        dlg.configure(bg=CLR_BG)
        dlg.transient(self)
        tk.Label(dlg, text=f"إدخال دفعة سجلات في «{TABLE_LABELS[table]}»",
                 font=FONT_BOLD, bg=CLR_HEADER, fg="white", anchor="e",
                 padx=16, pady=10).pack(fill="x")
        tk.Label(dlg, text="اكتب سجلاً في كل سطر، والقيم مفصولة بفاصلة وبهذا الترتيب:",
                 bg=CLR_BG, anchor="e").pack(fill="x", padx=16, pady=(12, 2))
        tk.Label(dlg, text="  ،  ".join(col_label(c[0]) for c in bcols), bg=CLR_BG,
                 fg=CLR_ACCENT_DARK, font=FONT_BOLD, wraplength=640, justify="right",
                 anchor="e").pack(fill="x", padx=16)
        f, txt = make_text(dlg, height=9)
        f.pack(fill="both", expand=True, padx=16, pady=10)
        tk.Label(dlg, text="التواريخ بصيغة 2025-09-01 ، والحقل الفارغ يُترك بين فاصلتين.",
                 bg=CLR_BG, fg="#7A8896", font=FONT_SMALL, anchor="e").pack(fill="x", padx=16)

        def submit():
            text = txt.get("1.0", "end").strip()
            if not text:
                messagebox.showwarning("تنبيه", "اكتب سجلاً واحداً على الأقل.", parent=dlg)
                return
            rows = []
            try:
                for n, rec in enumerate(csv.reader(text.splitlines(),
                                                   skipinitialspace=True), 1):
                    if not rec:
                        continue
                    if len(rec) != len(bcols):
                        raise ValueError(f"السطر {n}: عدد القيم {len(rec)} "
                                         f"والمطلوب {len(bcols)}.")
                    row = []
                    for (name, dtype, nullable), raw in zip(bcols, rec):
                        if raw.strip() == "" and nullable == "N":
                            raise ValueError(f"السطر {n}: الحقل «{col_label(name)}» إلزامي.")
                        row.append(convert_value(raw, dtype))
                    rows.append(tuple(row))
            except ValueError as e:
                messagebox.showerror("بيانات غير صحيحة", str(e), parent=dlg)
                return
            sql = (f"INSERT INTO {table} ({', '.join(c[0] for c in bcols)}) "
                   f"VALUES ({', '.join(':' + str(i + 1) for i in range(len(bcols)))})")

            def work():
                conn = self.open_conn()
                try:
                    cur = conn.cursor()
                    cur.executemany(sql, rows)
                    conn.commit()
                finally:
                    conn.close()
                return len(rows)

            def done(n):
                dlg.destroy()
                self.set_status(f"تم إدخال {n} سجل دفعة واحدة.", "ok")
                self.data_refresh()

            self.run_bg(work, done, "جارٍ إدخال الدفعة...")

        btns = tk.Frame(dlg, bg=CLR_BG)
        btns.pack(fill="x", padx=16, pady=(8, 14))
        ttk.Button(btns, text="إدخال الدفعة", style="Accent.TButton",
                   command=submit).pack(side="right", padx=4)
        ttk.Button(btns, text="إلغاء", command=dlg.destroy).pack(side="right", padx=4)
        dlg.wait_visibility()
        dlg.grab_set()

    # ==================================================================
    #  الصفحة: المنظار
    # ==================================================================
    def _build_page_view(self):
        body = self._page("view", "نتائج 2025 (المنظار)",
                          "الطلاب وعلاماتهم النهائية خلال عام 2025 مرتبة تنازلياً")
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="عرض نتائج المنظار", style="Accent.TButton",
                   command=self.view_show).pack(side="right", padx=4)
        ttk.Button(bar, text="إنشاء / تحديث المنظار",
                   command=self.view_create).pack(side="right", padx=4)
        self.lbl_view_count = tk.Label(bar, text="", bg=CLR_BG, fg=CLR_ACCENT_DARK,
                                       font=FONT_BOLD)
        self.lbl_view_count.pack(side="left", padx=6)

        pan = ttk.PanedWindow(body, orient="vertical")
        pan.pack(fill="both", expand=True)
        box1 = ttk.LabelFrame(pan, text="تعريف المنظار", style="Card.TLabelframe", padding=6)
        f1, txt = make_text(box1, height=9)
        f1.pack(fill="both", expand=True)
        txt.insert("1.0", VIEW_SQL + ";")
        txt.config(state="disabled")
        pan.add(box1, weight=2)

        box2 = ttk.LabelFrame(pan, text="نتائج المنظار", style="Card.TLabelframe", padding=6)
        cols = ("rank", "student_name", "course_name", "final_mark", "grade_letter")
        heads = ("#", "اسم الطالب", "اسم المقرر", "العلامة النهائية", "التقدير")
        f2, self.tree_view = make_tree(box2, cols, heads, (50, 260, 260, 140, 100))
        f2.pack(fill="both", expand=True)
        pan.add(box2, weight=4)

    def view_create(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                conn.cursor().execute(VIEW_SQL)
            finally:
                conn.close()
            return True

        def done(_):
            self.set_status("تم إنشاء المنظار بنجاح.", "ok")
            messagebox.showinfo("المنظار", "تم إنشاء المنظار بنجاح.")

        self.run_bg(work, done, "جارٍ إنشاء المنظار...")

    def view_show(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(VIEW_SELECT)
                return cur.fetchall()
            finally:
                conn.close()

        def done(rows):
            cols = ("rank", "student_name", "course_name", "final_mark", "grade_letter")
            heads = ("#", "اسم الطالب", "اسم المقرر", "العلامة النهائية", "التقدير")
            numbered = [[i + 1] + [fmt_cell(v) for v in r] for i, r in enumerate(rows)]
            fill_tree(self.tree_view, cols, numbered, heads, (50, 260, 260, 140, 100))
            self.lbl_view_count.config(text=f"عدد الصفوف: {len(rows)}")
            self.set_status("تم عرض نتائج المنظار.", "ok")
            if not rows:
                messagebox.showinfo("المنظار", "لا توجد نتائج. هل أدخلت البيانات "
                                                "وأنشأت المنظار؟")

        self.run_bg(work, done, "جارٍ قراءة المنظار...")

    # ==================================================================
    #  الصفحة: اختبار القادح
    # ==================================================================
    def _build_page_trigger(self):
        body = self._page("trigger", "اختبار القادح",
                          "منع تسجيل امتحان تاريخه أقدم من تاريخ اليوم")
        top = card(body)
        top.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(top, bg="white")
        inner.pack(fill="x", padx=16, pady=12)
        self.v_ok_date = tk.StringVar(
            value=(date.today() + timedelta(days=30)).strftime("%Y-%m-%d"))
        self.v_bad_date = tk.StringVar(
            value=(date.today() - timedelta(days=30)).strftime("%Y-%m-%d"))
        tk.Label(inner, text="تاريخ الامتحان الصحيح (مستقبلي):", bg="white",
                 font=FONT_BOLD).pack(side="right")
        ttk.Entry(inner, textvariable=self.v_ok_date, width=13, justify="center").pack(
            side="right", padx=8)
        tk.Label(inner, text="تاريخ الامتحان الخاطئ (قديم):", bg="white",
                 font=FONT_BOLD).pack(side="right", padx=(24, 0))
        ttk.Entry(inner, textvariable=self.v_bad_date, width=13, justify="center").pack(
            side="right", padx=8)

        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="إنشاء / تحديث القادح", style="Accent.TButton",
                   command=self.trg_create).pack(side="right", padx=4)
        ttk.Button(bar, text="اختبار إدخال صحيح", command=self.trg_test_valid).pack(
            side="right", padx=4)
        ttk.Button(bar, text="اختبار إدخال خاطئ", command=self.trg_test_invalid).pack(
            side="right", padx=4)
        ttk.Button(bar, text="حذف الامتحان التجريبي", command=self.trg_cleanup).pack(
            side="right", padx=4)

        pan = ttk.PanedWindow(body, orient="vertical")
        pan.pack(fill="both", expand=True)
        box1 = ttk.LabelFrame(pan, text="تعريف القادح", style="Card.TLabelframe", padding=6)
        f1, txt = make_text(box1, height=9)
        f1.pack(fill="both", expand=True)
        txt.insert("1.0", TRIGGER_SQL)
        txt.config(state="disabled")
        pan.add(box1, weight=2)

        box2 = ttk.LabelFrame(pan, text="سجل الاختبار", style="Card.TLabelframe", padding=6)
        f2, self.txt_trg = make_text(box2, height=8, mono=False, wrap="word")
        f2.pack(fill="both", expand=True)
        self.txt_trg.tag_configure("ok", foreground=CLR_OK)
        self.txt_trg.tag_configure("err", foreground=CLR_ERR)
        self.txt_trg.tag_configure("info", foreground=CLR_TEXT)
        pan.add(box2, weight=3)

    def trg_create(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                conn.cursor().execute(TRIGGER_SQL)
            finally:
                conn.close()
            return True

        def done(_):
            self._log(self.txt_trg, [("ok", "تم إنشاء القادح بنجاح.")])
            self.set_status("تم إنشاء القادح.", "ok")
            messagebox.showinfo("القادح", "تم إنشاء القادح بنجاح.")

        self.run_bg(work, done, "جارٍ إنشاء القادح...")

    def _trg_insert(self, date_text, commit):
        """يحاول إدخال امتحان بالتاريخ المعطى. يعيد (accepted, test_no, message)."""
        when = convert_value(date_text, "DATE")
        conn = self.open_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT NVL(MAX(test_no), 0) + 1 FROM UA_TEST")
            test_no = cur.fetchone()[0]
            cur.execute("SELECT MIN(kind_no) FROM UA_TEST_KIND")
            kind = cur.fetchone()[0]
            cur.execute("SELECT subj_ref, term_ref FROM UA_TEST WHERE ROWNUM = 1")
            row = cur.fetchone()
            if kind is None or row is None:
                raise RuntimeError("لا توجد بيانات كافية في جدولي الامتحانات وأنواع الامتحانات. "
                                   "أدخل البيانات أولاً.")
            subj, term = row
            try:
                cur.execute(
                    "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, "
                    "test_dt, max_mark, duration_min) "
                    "VALUES (:1, :2, :3, :4, :5, 100, 90)",
                    (test_no, kind, subj, term, when))
            except oracledb.DatabaseError as e:
                return False, test_no, format_db_error(e)
            if commit:
                conn.commit()
            else:
                conn.rollback()
            return True, test_no, "تم قبول الإدخال."
        finally:
            conn.close()

    def trg_test_valid(self):
        if not self.require_connection():
            return
        d = self.v_ok_date.get()

        def work():
            return self._trg_insert(d, commit=True)

        def done(res):
            ok, no, msg = res
            if ok:
                self.last_test_no = no
                self._log(self.txt_trg, [("ok", f"إدخال صحيح (التاريخ {d}): تم قبول الامتحان "
                                                f"رقم {no} وحُفظ في جدول الامتحانات.")])
                self.set_status("الإدخال الصحيح نجح.", "ok")
                messagebox.showinfo("إدخال صحيح", f"تم قبول الامتحان رقم {no} بتاريخ {d}.")
            else:
                self._log(self.txt_trg, [("err", f"إدخال صحيح: رُفض بشكل غير متوقع:\n{msg}")])
                messagebox.showerror("خطأ", msg)

        self.run_bg(work, done, "جارٍ اختبار الإدخال الصحيح...")

    def trg_test_invalid(self):
        if not self.require_connection():
            return
        d = self.v_bad_date.get()

        def work():
            return self._trg_insert(d, commit=False)   # لا يُحفظ أبداً

        def done(res):
            ok, no, msg = res
            if ok:
                self._log(self.txt_trg, [("err", f"إدخال خاطئ (التاريخ {d}): قُبل! "
                                                 f"القادح غير موجود. (تم التراجع)")])
                self.set_status("القادح لم يمنع الإدخال - أنشئه أولاً.", "err")
                messagebox.showwarning("تنبيه", "لم يُرفض الإدخال! أنشئ القادح أولاً.")
            else:
                self._log(self.txt_trg, [("ok", f"إدخال خاطئ (التاريخ {d}): رفض القادح "
                                                f"الإدخال:"), ("err", "    " + msg)])
                self.set_status("القادح منع الإدخال الخاطئ.", "ok")
                messagebox.showerror("رفض القادح",
                                     "تم منع تسجيل الامتحان لأن تاريخه قديم.\n\n" + msg)

        self.run_bg(work, done, "جارٍ اختبار الإدخال الخاطئ...")

    def trg_cleanup(self):
        if not self.require_connection():
            return
        if self.last_test_no is None:
            messagebox.showinfo("تنبيه", "لا يوجد امتحان تجريبي لحذفه.")
            return
        no = self.last_test_no

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute("DELETE FROM UA_TEST WHERE test_no = :1", (no,))
                conn.commit()
                return cur.rowcount
            finally:
                conn.close()

        def done(n):
            self.last_test_no = None
            self._log(self.txt_trg, [("info", f"تم حذف الامتحان التجريبي رقم {no} ({n} سجل).")])
            self.set_status("تم حذف الامتحان التجريبي.", "ok")

        self.run_bg(work, done, "جارٍ الحذف...")


# ==========================================================================
#  نقطة التشغيل
# ==========================================================================
def main():
    app = EduProApp()
    app.mainloop()


if __name__ == "__main__":
    main()# -*- coding: utf-8 -*-
"""
==========================================================================
 EduPro  -  نظام شؤون الجامعة (SDB601 - F25 - Assignment 1)
 Oracle + Python (tkinter / ttk + oracledb)
==========================================================================
 المكتبات المطلوبة:
     pip install oracledb
 (tkinter و ttk تأتيان مع Python / Anaconda / Spyder مسبقاً)

 التشغيل في Spyder:
     افتح الملف edupro.py ثم اضغط F5 (Run File).

 قبل التشغيل: عدّل إعدادات الاتصال في القسم الموضح أدناه،
 أو أدخلها من صفحة «الإعدادات» أسفل القائمة الجانبية في البرنامج.

 ملاحظة: هذا الإصدار يعتمد جداول ملف sql.sql كما هي (البادئة UA_)،
 ويعمل بالمستخدم المعرّف في إعدادات الاتصال (الافتراضي system).
==========================================================================
"""

import csv
import queue
import threading
import tkinter as tk
from datetime import datetime, date, timedelta
from tkinter import ttk, messagebox

import oracledb

# ==========================================================================
#  إعدادات الاتصال بقاعدة البيانات (عدّلها هنا)
# ==========================================================================
DB_USER = "system"                      # اسم مستخدم Oracle
DB_PASSWORD = "sa123456"                # كلمة المرور
DB_DSN = "localhost:1521/orcl"          # host:port/service_name
# ==========================================================================

APP_TITLE = "EduPro"
VIEW_NAME = "V_UA_RESULTS_2025"
TRIGGER_NAME = "TRG_UA_TEST_DATE_GUARD"

# ---------- ألوان وخطوط هادئة ومتناسقة ----------
CLR_BG = "#F3F6FA"
CLR_HEADER = "#1F3A5F"
CLR_ACCENT = "#2A7F9E"
CLR_ACCENT_DARK = "#1E6580"
CLR_OK = "#2E7D32"
CLR_ERR = "#B3261E"
CLR_WARN = "#B26A00"
CLR_TEXT = "#1B2733"
CLR_ROW_ALT = "#EAF1F8"

FONT_UI = ("Tahoma", 10)
FONT_BOLD = ("Tahoma", 10, "bold")
FONT_TITLE = ("Tahoma", 18, "bold")
FONT_SUB = ("Tahoma", 10)
FONT_MONO = ("Consolas", 10)

# ==========================================================================
#  تعريف الجداول (كما في ملف sql.sql) وترتيب الإنشاء
# ==========================================================================
TABLES = [
    "UA_PERSON", "UA_ADMIN_STAFF", "UA_FACULTY", "UA_DEPT", "UA_PROFESSOR",
    "UA_LEARNER", "UA_SUBJECT", "UA_SUBJECT_REQ", "UA_TERM", "UA_TEACH_ASSIGN",
    "UA_REGISTRATION", "UA_COURSE_RESULT", "UA_TEST_KIND", "UA_TEST",
    "UA_TEST_MARK", "UA_PROF_TRANSFER",
]
DROP_ORDER = list(reversed(TABLES))

# أعمدة لها قيمة افتراضية في التصميم (تُترك فارغة ليأخذ Oracle القيمة الافتراضية)
DEFAULTED_COLUMNS = {
    "UA_PERSON": ["ACC_STATUS"],
    "UA_REGISTRATION": ["REG_STATE"],
}

DDL_STATEMENTS = [
    ("CREATE TABLE UA_PERSON", """
CREATE TABLE UA_PERSON (
  person_no  NUMBER(8),
  first_name  VARCHAR2(20) NOT NULL,
  second_name  VARCHAR2(20) NOT NULL,
  last_name  VARCHAR2(20) NOT NULL,
  birth_dt   DATE,
  home_addr  VARCHAR2(120),
  phone_no   VARCHAR2(20),
  CONSTRAINT pk_ua_person PRIMARY KEY (person_no)
)"""),
    ("ALTER TABLE UA_PERSON (soft delete columns)", """
ALTER TABLE UA_PERSON ADD (
  acc_status         VARCHAR2(12) DEFAULT 'ACTIVE' NOT NULL,
  acc_status_dt      DATE,
  acc_status_reason  VARCHAR2(200),
  acc_status_by      NUMBER(8)
)"""),
    ("ALTER TABLE UA_PERSON ADD ck_ua_person_status", """
ALTER TABLE UA_PERSON ADD CONSTRAINT ck_ua_person_status
  CHECK (acc_status IN ('ACTIVE','SUSPENDED','DISMISSED','WITHDRAWN'))"""),
    ("CREATE TABLE UA_ADMIN_STAFF", """
CREATE TABLE UA_ADMIN_STAFF (
  staff_no   NUMBER(8),
  job_title  VARCHAR2(60),
  hire_dt    DATE,
  email        VARCHAR2(100),
  CONSTRAINT pk_ua_admin   PRIMARY KEY (staff_no),
  CONSTRAINT fk_ua_admin_p FOREIGN KEY (staff_no) REFERENCES UA_PERSON (person_no)
)"""),
    ("ALTER TABLE UA_PERSON ADD fk_ua_person_stby", """
ALTER TABLE UA_PERSON ADD CONSTRAINT fk_ua_person_stby
  FOREIGN KEY (acc_status_by) REFERENCES UA_ADMIN_STAFF (staff_no)"""),
    ("CREATE TABLE UA_FACULTY", """
CREATE TABLE UA_FACULTY (
  fac_no     NUMBER(4),
  fac_title  VARCHAR2(60) NOT NULL,
  fac_place  VARCHAR2(80),
  CONSTRAINT pk_ua_faculty PRIMARY KEY (fac_no)
)"""),
    ("CREATE TABLE UA_DEPT", """
CREATE TABLE UA_DEPT (
  dept_no      NUMBER(4),
  dept_title   VARCHAR2(60) NOT NULL,
  fac_ref      NUMBER(4) NOT NULL,
  chair_ref    NUMBER(8),
  study_years  NUMBER(2),
  CONSTRAINT pk_ua_dept     PRIMARY KEY (dept_no),
  CONSTRAINT fk_ua_dept_fac FOREIGN KEY (fac_ref) REFERENCES UA_FACULTY (fac_no)
)"""),
    ("CREATE TABLE UA_PROFESSOR", """
CREATE TABLE UA_PROFESSOR (
  prof_no      NUMBER(8),
  monthly_pay  NUMBER(10,2),
  hire_dt      DATE,
  email        VARCHAR2(100),
  dept_ref     NUMBER(4) NOT NULL,
  hired_by     NUMBER(8),
  CONSTRAINT pk_ua_prof      PRIMARY KEY (prof_no),
  CONSTRAINT fk_ua_prof_p    FOREIGN KEY (prof_no)  REFERENCES UA_PERSON (person_no),
  CONSTRAINT fk_ua_prof_dept FOREIGN KEY (dept_ref) REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_prof_adm  FOREIGN KEY (hired_by) REFERENCES UA_ADMIN_STAFF (staff_no)
)"""),
    ("CREATE TABLE UA_LEARNER", """
CREATE TABLE UA_LEARNER (
  learner_no   NUMBER(8),
  email        VARCHAR2(100),
  enroll_dt    DATE NOT NULL,
  dept_ref     NUMBER(4) NOT NULL,
  admitted_by  NUMBER(8),
  CONSTRAINT pk_ua_learner      PRIMARY KEY (learner_no),
  CONSTRAINT uq_ua_learner_mail UNIQUE (email),
  CONSTRAINT fk_ua_learner_p    FOREIGN KEY (learner_no)  REFERENCES UA_PERSON (person_no),
  CONSTRAINT fk_ua_learner_dept FOREIGN KEY (dept_ref)    REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_learner_adm  FOREIGN KEY (admitted_by) REFERENCES UA_ADMIN_STAFF (staff_no)
)"""),
    ("ALTER TABLE UA_DEPT ADD fk_ua_dept_chair (circular FK)", """
ALTER TABLE UA_DEPT ADD CONSTRAINT fk_ua_dept_chair
  FOREIGN KEY (chair_ref) REFERENCES UA_PROFESSOR (prof_no)"""),
    ("CREATE TABLE UA_SUBJECT", """
CREATE TABLE UA_SUBJECT (
  subj_no     NUMBER(5),
  subj_title  VARCHAR2(80) NOT NULL,
  credit_hrs  NUMBER(2),
  subj_desc   VARCHAR2(300),
  dept_ref    NUMBER(4) NOT NULL,
  CONSTRAINT pk_ua_subject      PRIMARY KEY (subj_no),
  CONSTRAINT fk_ua_subject_dept FOREIGN KEY (dept_ref) REFERENCES UA_DEPT (dept_no)
)"""),
    ("CREATE TABLE UA_SUBJECT_REQ", """
CREATE TABLE UA_SUBJECT_REQ (
  subj_ref  NUMBER(5),
  req_ref   NUMBER(5),
  CONSTRAINT pk_ua_subj_req    PRIMARY KEY (subj_ref, req_ref),
  CONSTRAINT fk_ua_subj_req_s  FOREIGN KEY (subj_ref) REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_subj_req_r  FOREIGN KEY (req_ref)  REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT ck_ua_subj_req    CHECK (subj_ref <> req_ref)
)"""),
    ("CREATE TABLE UA_TERM", """
CREATE TABLE UA_TERM (
  term_no     NUMBER(4),
  term_title  VARCHAR2(20) NOT NULL,
  term_year   NUMBER(4) NOT NULL,
  CONSTRAINT pk_ua_term PRIMARY KEY (term_no),
  CONSTRAINT uq_ua_term UNIQUE (term_title, term_year)
)"""),
    ("CREATE TABLE UA_TEACH_ASSIGN", """
CREATE TABLE UA_TEACH_ASSIGN (
  prof_ref  NUMBER(8),
  subj_ref  NUMBER(5),
  term_ref  NUMBER(4),
  CONSTRAINT pk_ua_teach   PRIMARY KEY (prof_ref, subj_ref, term_ref),
  CONSTRAINT fk_ua_teach_p FOREIGN KEY (prof_ref) REFERENCES UA_PROFESSOR (prof_no),
  CONSTRAINT fk_ua_teach_s FOREIGN KEY (subj_ref) REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_teach_t FOREIGN KEY (term_ref) REFERENCES UA_TERM (term_no)
)"""),
    ("CREATE TABLE UA_REGISTRATION", """
CREATE TABLE UA_REGISTRATION (
  reg_no       NUMBER(8),
  learner_ref  NUMBER(8) NOT NULL,
  subj_ref     NUMBER(5) NOT NULL,
  term_ref     NUMBER(4) NOT NULL,
  reg_dt       DATE,
  reg_state    VARCHAR2(10) DEFAULT 'ENROLLED',
  CONSTRAINT pk_ua_reg    PRIMARY KEY (reg_no),
  CONSTRAINT fk_ua_reg_l  FOREIGN KEY (learner_ref) REFERENCES UA_LEARNER (learner_no),
  CONSTRAINT fk_ua_reg_s  FOREIGN KEY (subj_ref)    REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_reg_t  FOREIGN KEY (term_ref)    REFERENCES UA_TERM (term_no),
  CONSTRAINT uq_ua_reg    UNIQUE (learner_ref, subj_ref, term_ref),
  CONSTRAINT ck_ua_reg_st CHECK (reg_state IN ('ENROLLED','COMPLETED','WITHDRAWN'))
)"""),
    ("CREATE TABLE UA_COURSE_RESULT", """
CREATE TABLE UA_COURSE_RESULT (
  reg_ref       NUMBER(8),
  final_mark    NUMBER(5,2),
  grade_letter  VARCHAR2(2),
  pass_flag     CHAR(1),
  CONSTRAINT pk_ua_cres    PRIMARY KEY (reg_ref),
  CONSTRAINT fk_ua_cres_r  FOREIGN KEY (reg_ref) REFERENCES UA_REGISTRATION (reg_no),
  CONSTRAINT ck_ua_cres_pf CHECK (pass_flag IN ('Y','N'))
)"""),
    ("CREATE TABLE UA_TEST_KIND", """
CREATE TABLE UA_TEST_KIND (
  kind_no     NUMBER(2),
  kind_title  VARCHAR2(30) NOT NULL,
  CONSTRAINT pk_ua_tkind PRIMARY KEY (kind_no),
  CONSTRAINT uq_ua_tkind UNIQUE (kind_title)
)"""),
    ("CREATE TABLE UA_TEST", """
CREATE TABLE UA_TEST (
  test_no       NUMBER(6),
  kind_ref      NUMBER(2) NOT NULL,
  subj_ref      NUMBER(5) NOT NULL,
  term_ref      NUMBER(4) NOT NULL,
  test_dt       DATE NOT NULL,
  max_mark      NUMBER(5,2),
  duration_min  NUMBER(4),
  CONSTRAINT pk_ua_test   PRIMARY KEY (test_no),
  CONSTRAINT fk_ua_test_k FOREIGN KEY (kind_ref) REFERENCES UA_TEST_KIND (kind_no),
  CONSTRAINT fk_ua_test_s FOREIGN KEY (subj_ref) REFERENCES UA_SUBJECT (subj_no),
  CONSTRAINT fk_ua_test_t FOREIGN KEY (term_ref) REFERENCES UA_TERM (term_no)
)"""),
    ("CREATE TABLE UA_TEST_MARK", """
CREATE TABLE UA_TEST_MARK (
  learner_ref  NUMBER(8),
  test_ref     NUMBER(6),
  mark         NUMBER(5,2),
  CONSTRAINT pk_ua_tmark   PRIMARY KEY (learner_ref, test_ref),
  CONSTRAINT fk_ua_tmark_l FOREIGN KEY (learner_ref) REFERENCES UA_LEARNER (learner_no),
  CONSTRAINT fk_ua_tmark_t FOREIGN KEY (test_ref)    REFERENCES UA_TEST (test_no)
)"""),
    ("CREATE TABLE UA_PROF_TRANSFER", """
CREATE TABLE UA_PROF_TRANSFER (
  transfer_no  NUMBER(8),
  prof_ref     NUMBER(8) NOT NULL,
  from_dept    NUMBER(4) NOT NULL,
  to_dept      NUMBER(4) NOT NULL,
  transfer_dt  DATE NOT NULL,
  approved_by  NUMBER(8) NOT NULL,
  CONSTRAINT pk_ua_ptrans   PRIMARY KEY (transfer_no),
  CONSTRAINT fk_ua_ptrans_p FOREIGN KEY (prof_ref)    REFERENCES UA_PROFESSOR (prof_no),
  CONSTRAINT fk_ua_ptrans_f FOREIGN KEY (from_dept)   REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_ptrans_t FOREIGN KEY (to_dept)     REFERENCES UA_DEPT (dept_no),
  CONSTRAINT fk_ua_ptrans_a FOREIGN KEY (approved_by) REFERENCES UA_ADMIN_STAFF (staff_no),
  CONSTRAINT ck_ua_ptrans   CHECK (from_dept <> to_dept)
)"""),
    ("ALTER TABLE UA_COURSE_RESULT ADD ck_ua_cres_mark", """
ALTER TABLE UA_COURSE_RESULT ADD CONSTRAINT ck_ua_cres_mark
  CHECK (final_mark BETWEEN 0 AND 100)"""),
    ("ALTER TABLE UA_COURSE_RESULT ADD ck_ua_cres_grade", """
ALTER TABLE UA_COURSE_RESULT ADD CONSTRAINT ck_ua_cres_grade
  CHECK (grade_letter IN ('A','B','C','D','E','F'))"""),
    ("ALTER TABLE UA_TEST ADD ck_ua_test_max", """
ALTER TABLE UA_TEST ADD CONSTRAINT ck_ua_test_max
  CHECK (max_mark > 0)"""),
    ("ALTER TABLE UA_TEST_MARK ADD ck_ua_tmark_mark", """
ALTER TABLE UA_TEST_MARK ADD CONSTRAINT ck_ua_tmark_mark
  CHECK (mark >= 0)"""),
    ("CREATE TRIGGER TRG_UA_MARK_LIMIT (mark <= max_mark)", """
CREATE OR REPLACE TRIGGER TRG_UA_MARK_LIMIT
BEFORE INSERT OR UPDATE OF mark, test_ref ON UA_TEST_MARK
FOR EACH ROW
DECLARE
  v_max UA_TEST.max_mark%TYPE;
BEGIN
  SELECT max_mark INTO v_max FROM UA_TEST WHERE test_no = :NEW.test_ref;
  IF :NEW.mark > v_max THEN
    RAISE_APPLICATION_ERROR(-20002,
      'Invalid mark ' || :NEW.mark || ': it exceeds the maximum mark (' ||
      v_max || ') of test ' || :NEW.test_ref || '. Operation rejected.');
  END IF;
EXCEPTION
  WHEN NO_DATA_FOUND THEN NULL;
END;"""),
    ("CREATE TRIGGER TRG_UA_DEPT_CHAIR (chair belongs to the department)", """
CREATE OR REPLACE TRIGGER TRG_UA_DEPT_CHAIR
BEFORE INSERT OR UPDATE OF chair_ref ON UA_DEPT
FOR EACH ROW
DECLARE
  v_dept UA_PROFESSOR.dept_ref%TYPE;
BEGIN
  IF :NEW.chair_ref IS NOT NULL THEN
    SELECT dept_ref INTO v_dept FROM UA_PROFESSOR WHERE prof_no = :NEW.chair_ref;
    IF v_dept <> :NEW.dept_no THEN
      RAISE_APPLICATION_ERROR(-20003,
        'Invalid chair: professor ' || :NEW.chair_ref ||
        ' does not work in department ' || :NEW.dept_no || '. Operation rejected.');
    END IF;
  END IF;
EXCEPTION
  WHEN NO_DATA_FOUND THEN NULL;
END;"""),
    ("CREATE TRIGGER TRG_UA_PROF_CHAIR_MOVE (a chair cannot leave his department)", """
CREATE OR REPLACE TRIGGER TRG_UA_PROF_CHAIR_MOVE
BEFORE UPDATE OF dept_ref ON UA_PROFESSOR
FOR EACH ROW
DECLARE
  v_cnt NUMBER;
BEGIN
  IF :NEW.dept_ref <> :OLD.dept_ref THEN
    SELECT COUNT(*) INTO v_cnt FROM UA_DEPT
     WHERE chair_ref = :OLD.prof_no AND dept_no = :OLD.dept_ref;
    IF v_cnt > 0 THEN
      RAISE_APPLICATION_ERROR(-20004,
        'Professor ' || :OLD.prof_no || ' is the chair of department ' ||
        :OLD.dept_ref || ' and cannot be moved before a new chair is appointed.');
    END IF;
  END IF;
END;"""),
]

# أكواد ORA التي تعني "العنصر موجود مسبقاً" فنتجاوزها دون اعتبارها خطأً
ALREADY_EXISTS_CODES = {955, 2260, 2264, 2275, 1430}

# ==========================================================================
#  البيانات التجريبية (نفس محتوى ملف 02_insert_data.sql حرفياً)
#  كل عنصر: (اسم المجموعة، [تعليمات SQL]) وبالترتيب الذي يحترم المفاتيح الأجنبية
# ==========================================================================
SAMPLE_DATA = [
    ('UA_FACULTY', [
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (1, 'Faculty of Informatics', 'Main Campus')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (2, 'Faculty of Engineering', 'North Campus')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (3, 'Faculty of Science', 'Main Campus')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (4, 'Faculty of Economics', 'City Center')",
        "INSERT INTO UA_FACULTY (fac_no, fac_title, fac_place) VALUES (5, 'Faculty of Languages', 'West Campus')",
    ]),
    ('UA_PERSON', [
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1001, 'Jood', 'Omar', 'Ibrahim', DATE '1977-11-27', 'Damascus - Street 10', '0974103220')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1002, 'Dalia', 'Karim', 'Kanaan', DATE '1980-09-01', 'Aleppo - Street 11', '0959829715')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1003, 'Omar', 'Majd', 'Darwish', DATE '1987-10-08', 'Homs - Street 12', '0918829601')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1004, 'Karim', 'Ziad', 'Qassem', DATE '1987-07-04', 'Latakia - Street 13', '0915818526')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (1005, 'Rami', 'Fadi', 'Haddad', DATE '1985-03-19', 'Hama - Street 14', '0932145870')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2001, 'Yousef', 'Omar', 'Khoury', DATE '1963-04-13', 'Damascus - Street 10', '0923334298')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2002, 'Samer', 'Karim', 'Aziz', DATE '1961-10-01', 'Aleppo - Street 11', '0984324932')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2003, 'Wael', 'Majd', 'Youssef', DATE '1962-04-25', 'Homs - Street 12', '0935413626')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2004, 'Anas', 'Ziad', 'Saleh', DATE '1982-04-26', 'Latakia - Street 13', '0995724846')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2005, 'Lina', 'Nabil', 'Ibrahim', DATE '1974-06-17', 'Hama - Street 14', '0914111071')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2006, 'Noor', 'Omar', 'Kanaan', DATE '1963-09-07', 'Tartus - Street 15', '0937941104')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2007, 'Salma', 'Karim', 'Darwish', DATE '1967-10-02', 'Damascus - Street 16', '0925577982')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2008, 'Hiba', 'Majd', 'Qassem', DATE '1964-09-12', 'Aleppo - Street 17', '0921622603')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2009, 'Ahmad', 'Ziad', 'Khoury', DATE '1974-05-15', 'Homs - Street 18', '0987490478')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2010, 'Hassan', 'Nabil', 'Aziz', DATE '1983-06-17', 'Latakia - Street 19', '0969949500')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2011, 'Fadi', 'Omar', 'Youssef', DATE '1985-08-13', 'Hama - Street 20', '0919714921')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (2012, 'Adnan', 'Karim', 'Saleh', DATE '1983-10-14', 'Tartus - Street 21', '0997884896')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3001, 'Ziad', 'Omar', 'Ibrahim', DATE '2000-06-28', 'Damascus - Street 10', '0992092954')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3002, 'Nabil', 'Karim', 'Kanaan', DATE '2001-06-08', 'Aleppo - Street 11', '0983009462')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3003, 'Maya', 'Majd', 'Darwish', DATE '2004-10-10', 'Homs - Street 12', '0931598691')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3004, 'Layla', 'Ziad', 'Qassem', DATE '2002-06-10', 'Latakia - Street 13', '0958458093')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3005, 'Rima', 'Nabil', 'Khoury', DATE '2000-09-05', 'Hama - Street 14', '0999468405')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3006, 'Roula', 'Omar', 'Aziz', DATE '2002-09-09', 'Tartus - Street 15', '0985695696')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3007, 'Khaled', 'Karim', 'Youssef', DATE '2005-03-01', 'Damascus - Street 16', '0957116121')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3008, 'Tariq', 'Majd', 'Saleh', DATE '2005-10-18', 'Aleppo - Street 17', '0989068829')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3009, 'Bassel', 'Ziad', 'Ibrahim', DATE '2004-09-19', 'Homs - Street 18', '0930639727')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3010, 'Maher', 'Nabil', 'Kanaan', DATE '2004-07-27', 'Latakia - Street 19', '0956083375')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3011, 'Sara', 'Omar', 'Darwish', DATE '2004-04-10', 'Hama - Street 20', '0988922356')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3012, 'Dina', 'Karim', 'Qassem', DATE '2000-09-19', 'Tartus - Street 21', '0964729142')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3013, 'Reem', 'Majd', 'Khoury', DATE '2005-01-07', 'Damascus - Street 22', '0937780015')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3014, 'Nada', 'Ziad', 'Aziz', DATE '2001-04-05', 'Aleppo - Street 23', '0994832858')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3015, 'Yara', 'Nabil', 'Youssef', DATE '2003-10-25', 'Homs - Street 24', '0930287503')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3016, 'Yousef', 'Omar', 'Saleh', DATE '2002-09-01', 'Latakia - Street 25', '0922681318')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3017, 'Samer', 'Karim', 'Ibrahim', DATE '2004-07-07', 'Hama - Street 26', '0929098258')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3018, 'Wael', 'Majd', 'Kanaan', DATE '2001-11-08', 'Tartus - Street 27', '0952289832')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3019, 'Anas', 'Ziad', 'Darwish', DATE '2002-11-05', 'Damascus - Street 28', '0994358612')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3020, 'Lina', 'Nabil', 'Qassem', DATE '2002-12-12', 'Aleppo - Street 29', '0930209223')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3021, 'Noor', 'Omar', 'Khoury', DATE '2003-04-20', 'Homs - Street 30', '0970505150')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3022, 'Salma', 'Karim', 'Aziz', DATE '2001-02-17', 'Latakia - Street 31', '0930566402')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3023, 'Hiba', 'Majd', 'Youssef', DATE '2001-11-14', 'Hama - Street 32', '0952321185')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3024, 'Ahmad', 'Ziad', 'Saleh', DATE '2005-11-21', 'Tartus - Street 33', '0988971509')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3025, 'Hassan', 'Nabil', 'Ibrahim', DATE '2004-04-01', 'Damascus - Street 34', '0957379714')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3026, 'Fadi', 'Omar', 'Kanaan', DATE '2005-12-17', 'Aleppo - Street 35', '0957957043')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3027, 'Adnan', 'Karim', 'Darwish', DATE '2002-09-16', 'Homs - Street 36', '0953749494')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3028, 'Ghassan', 'Majd', 'Qassem', DATE '2002-02-05', 'Latakia - Street 37', '0951280694')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3029, 'Rana', 'Ziad', 'Khoury', DATE '2005-09-15', 'Hama - Street 38', '0992811175')",
        "INSERT INTO UA_PERSON (person_no, first_name, second_name, last_name, birth_dt, home_addr, phone_no) VALUES (3030, 'Hala', 'Nabil', 'Aziz', DATE '2003-10-20', 'Tartus - Street 39', '0966008999')",
    ]),
    ('UA_ADMIN_STAFF', [
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1001, 'Registrar', DATE '2010-09-01', 'jood.ibrahim.1001@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1002, 'Student Affairs Officer', DATE '2011-09-01', 'dalia.kanaan.1002@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1003, 'HR Officer', DATE '2012-09-01', 'omar.darwish.1003@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1004, 'Faculty Affairs Officer', DATE '2013-09-01', 'karim.qassem.1004@example.edu')",
        "INSERT INTO UA_ADMIN_STAFF (staff_no, job_title, hire_dt, email) VALUES (1005, 'Exams Officer', DATE '2014-09-01', 'rami.haddad.1005@example.edu')",
    ]),
    ('UA_DEPT', [
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (1, 'Computer Science', 1, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (2, 'Information Technology', 1, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (3, 'Software Engineering', 2, 5)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (4, 'Network Engineering', 2, 5)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (5, 'Mathematics', 3, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (6, 'Physics', 3, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (7, 'Business Administration', 4, 4)",
        "INSERT INTO UA_DEPT (dept_no, dept_title, fac_ref, study_years) VALUES (8, 'Accounting', 4, 4)",
    ]),
    ('UA_PROFESSOR', [
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2001, 1742.00, DATE '2005-09-01', 1, 1001, 'yousef.khoury.2001@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2002, 1944.00, DATE '2006-09-01', 2, 1002, 'samer.aziz.2002@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2003, 954.00, DATE '2007-09-01', 3, 1003, 'wael.youssef.2003@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2004, 1714.00, DATE '2008-09-01', 4, 1004, 'anas.saleh.2004@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2005, 2119.00, DATE '2009-09-01', 5, 1001, 'lina.ibrahim.2005@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2006, 1149.00, DATE '2010-09-01', 6, 1002, 'noor.kanaan.2006@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2007, 2506.00, DATE '2011-09-01', 7, 1003, 'salma.darwish.2007@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2008, 2100.00, DATE '2012-09-01', 8, 1004, 'hiba.qassem.2008@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2009, 1260.00, DATE '2013-09-01', 1, 1001, 'ahmad.khoury.2009@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2010, 1988.00, DATE '2014-09-01', 2, 1002, 'hassan.aziz.2010@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2011, 2450.00, DATE '2015-09-01', 3, 1003, 'fadi.youssef.2011@example.edu')",
        "INSERT INTO UA_PROFESSOR (prof_no, monthly_pay, hire_dt, dept_ref, hired_by, email) VALUES (2012, 2102.00, DATE '2016-09-01', 4, 1004, 'adnan.saleh.2012@example.edu')",
    ]),
    ('UA_LEARNER', [
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3001, 'ziad.ibrahim.3001@example.edu', DATE '2015-09-15', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3002, 'nabil.kanaan.3002@example.edu', DATE '2016-09-12', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3003, 'maya.darwish.3003@example.edu', DATE '2015-10-01', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3004, 'layla.qassem.3004@example.edu', DATE '2023-09-04', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3005, 'rima.khoury.3005@example.edu', DATE '2020-09-05', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3006, 'roula.aziz.3006@example.edu', DATE '2021-09-06', 6, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3007, 'khaled.youssef.3007@example.edu', DATE '2022-09-07', 7, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3008, 'tariq.saleh.3008@example.edu', DATE '2023-09-08', 8, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3009, 'bassel.ibrahim.3009@example.edu', DATE '2020-09-09', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3010, 'maher.kanaan.3010@example.edu', DATE '2021-09-10', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3011, 'sara.darwish.3011@example.edu', DATE '2022-09-11', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3012, 'dina.qassem.3012@example.edu', DATE '2023-09-12', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3013, 'reem.khoury.3013@example.edu', DATE '2020-09-13', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3014, 'nada.aziz.3014@example.edu', DATE '2021-09-14', 6, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3015, 'yara.youssef.3015@example.edu', DATE '2022-09-15', 7, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3016, 'yousef.saleh.3016@example.edu', DATE '2023-09-16', 8, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3017, 'samer.ibrahim.3017@example.edu', DATE '2020-09-17', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3018, 'wael.kanaan.3018@example.edu', DATE '2021-09-18', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3019, 'anas.darwish.3019@example.edu', DATE '2022-09-19', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3020, 'lina.qassem.3020@example.edu', DATE '2023-09-20', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3021, 'noor.khoury.3021@example.edu', DATE '2020-09-01', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3022, 'salma.aziz.3022@example.edu', DATE '2021-09-02', 6, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3023, 'hiba.youssef.3023@example.edu', DATE '2022-09-03', 7, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3024, 'ahmad.saleh.3024@example.edu', DATE '2023-09-04', 8, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3025, 'hassan.ibrahim.3025@example.edu', DATE '2020-09-05', 1, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3026, 'fadi.kanaan.3026@example.edu', DATE '2021-09-06', 2, 1002)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3027, 'adnan.darwish.3027@example.edu', DATE '2022-09-07', 3, 1003)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3028, 'ghassan.qassem.3028@example.edu', DATE '2023-09-08', 4, 1004)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3029, 'rana.khoury.3029@example.edu', DATE '2020-09-09', 5, 1001)",
        "INSERT INTO UA_LEARNER (learner_no, email, enroll_dt, dept_ref, admitted_by) VALUES (3030, 'hala.aziz.3030@example.edu', DATE '2021-09-10', 6, 1002)",
    ]),
    ('UA_DEPT (تعيين رؤساء الأقسام)', [
        'UPDATE UA_DEPT SET chair_ref = 2001 WHERE dept_no = 1',
        'UPDATE UA_DEPT SET chair_ref = 2002 WHERE dept_no = 2',
        'UPDATE UA_DEPT SET chair_ref = 2003 WHERE dept_no = 3',
        'UPDATE UA_DEPT SET chair_ref = 2004 WHERE dept_no = 4',
        'UPDATE UA_DEPT SET chair_ref = 2005 WHERE dept_no = 5',
        'UPDATE UA_DEPT SET chair_ref = 2006 WHERE dept_no = 6',
        'UPDATE UA_DEPT SET chair_ref = 2007 WHERE dept_no = 7',
        'UPDATE UA_DEPT SET chair_ref = 2008 WHERE dept_no = 8',
    ]),
    ('UA_SUBJECT', [
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (101, 'Database Systems', 3, 'Database Systems - course description', 1)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (102, 'Data Structures', 4, 'Data Structures - course description', 1)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (103, 'Web Development', 3, 'Web Development - course description', 2)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (104, 'Information Security', 4, 'Information Security - course description', 2)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (105, 'Software Testing', 3, 'Software Testing - course description', 3)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (106, 'Requirements Engineering', 4, 'Requirements Engineering - course description', 3)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (107, 'Computer Networks', 3, 'Computer Networks - course description', 4)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (108, 'Network Security', 4, 'Network Security - course description', 4)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (109, 'Linear Algebra', 3, 'Linear Algebra - course description', 5)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (110, 'Probability and Statistics', 4, 'Probability and Statistics - course description', 5)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (111, 'Classical Mechanics', 3, 'Classical Mechanics - course description', 6)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (112, 'Electromagnetism', 4, 'Electromagnetism - course description', 6)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (113, 'Principles of Management', 3, 'Principles of Management - course description', 7)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (114, 'Marketing', 4, 'Marketing - course description', 7)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (115, 'Financial Accounting', 3, 'Financial Accounting - course description', 8)",
        "INSERT INTO UA_SUBJECT (subj_no, subj_title, credit_hrs, subj_desc, dept_ref) VALUES (116, 'Cost Accounting', 4, 'Cost Accounting - course description', 8)",
    ]),
    ('UA_SUBJECT_REQ', [
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (102, 101)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (104, 103)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (106, 105)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (108, 107)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (110, 109)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (112, 111)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (114, 113)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (116, 115)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (106, 102)',
        'INSERT INTO UA_SUBJECT_REQ (subj_ref, req_ref) VALUES (108, 104)',
    ]),
    ('UA_TERM', [
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (1, 'Fall', 2024)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (2, 'Spring', 2025)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (3, 'Summer', 2025)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (4, 'Fall', 2025)",
        "INSERT INTO UA_TERM (term_no, term_title, term_year) VALUES (5, 'Spring', 2026)",
    ]),
    ('UA_TEACH_ASSIGN', [
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 101, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 101, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 101, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 102, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2001, 102, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 103, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 103, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 103, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 104, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2002, 104, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 105, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 105, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 105, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 106, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2003, 106, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 107, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 107, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 108, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2004, 108, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 109, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 110, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 110, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2005, 110, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 111, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 111, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 111, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 112, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2006, 112, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 113, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 113, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 113, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 114, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2007, 114, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 115, 1)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 115, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 115, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 116, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 116, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2008, 116, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 101, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 101, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 102, 3)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2009, 102, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 103, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 103, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 104, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2010, 104, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 105, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 105, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 106, 4)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2011, 106, 5)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2012, 107, 2)',
        'INSERT INTO UA_TEACH_ASSIGN (prof_ref, subj_ref, term_ref) VALUES (2012, 108, 4)',
    ]),
    ('UA_REGISTRATION', [
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5001, 3001, 101, 1, DATE '2024-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5002, 3001, 102, 2, DATE '2025-02-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5003, 3001, 102, 3, DATE '2025-06-20', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5004, 3001, 106, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5005, 3001, 110, 5, DATE '2026-02-10', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5006, 3001, 103, 4, DATE '2025-09-10', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5007, 3002, 103, 1, DATE '2024-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5008, 3002, 104, 2, DATE '2025-02-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5009, 3002, 109, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5010, 3003, 105, 1, DATE '2024-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5011, 3003, 106, 2, DATE '2025-02-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5012, 3003, 112, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5013, 3004, 107, 1, DATE '2024-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5014, 3004, 108, 2, DATE '2025-02-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5015, 3004, 115, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5016, 3004, 109, 5, DATE '2026-02-13', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5017, 3005, 109, 1, DATE '2024-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5018, 3005, 110, 2, DATE '2025-02-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5019, 3005, 102, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5020, 3006, 111, 1, DATE '2024-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5021, 3006, 112, 2, DATE '2025-02-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5022, 3006, 112, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5023, 3006, 105, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5024, 3007, 113, 1, DATE '2024-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5025, 3007, 114, 2, DATE '2025-02-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5026, 3007, 108, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5027, 3007, 109, 5, DATE '2026-02-16', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5028, 3008, 115, 1, DATE '2024-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5029, 3008, 116, 2, DATE '2025-02-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5030, 3008, 111, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5031, 3008, 101, 4, DATE '2025-09-17', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5032, 3009, 101, 1, DATE '2024-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5033, 3009, 102, 2, DATE '2025-02-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5034, 3009, 114, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5035, 3010, 103, 1, DATE '2024-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5036, 3010, 104, 2, DATE '2025-02-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5037, 3010, 101, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5038, 3010, 107, 5, DATE '2026-02-19', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5039, 3011, 105, 2, DATE '2025-02-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5040, 3011, 106, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5041, 3011, 106, 5, DATE '2026-02-10', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5042, 3011, 104, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5043, 3012, 107, 2, DATE '2025-02-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5044, 3012, 108, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5045, 3012, 109, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5046, 3013, 109, 2, DATE '2025-02-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5047, 3013, 110, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5048, 3013, 111, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5049, 3013, 106, 5, DATE '2026-02-12', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5050, 3014, 111, 2, DATE '2025-02-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5051, 3014, 112, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5052, 3014, 113, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5053, 3015, 113, 2, DATE '2025-02-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5054, 3015, 114, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5055, 3015, 116, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5056, 3015, 115, 4, DATE '2025-09-14', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5057, 3016, 115, 2, DATE '2025-02-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5058, 3016, 116, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5059, 3016, 116, 5, DATE '2026-02-15', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5060, 3016, 103, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5061, 3016, 105, 5, DATE '2026-02-15', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5062, 3017, 101, 2, DATE '2025-02-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5063, 3017, 102, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5064, 3017, 106, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5065, 3018, 103, 2, DATE '2025-02-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5066, 3018, 104, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5067, 3018, 109, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5068, 3019, 105, 2, DATE '2025-02-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5069, 3019, 106, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5070, 3019, 112, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5071, 3019, 104, 5, DATE '2026-02-18', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5072, 3020, 107, 2, DATE '2025-02-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5073, 3020, 108, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5074, 3020, 115, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5075, 3021, 109, 2, DATE '2025-02-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5076, 3021, 110, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5077, 3021, 110, 5, DATE '2026-02-10', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5078, 3021, 102, 4, DATE '2025-09-10', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5079, 3022, 111, 2, DATE '2025-02-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5080, 3022, 112, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5081, 3022, 105, 4, DATE '2025-09-11', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5082, 3022, 103, 5, DATE '2026-02-11', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5083, 3022, 113, 4, DATE '2025-09-11', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5084, 3023, 113, 2, DATE '2025-02-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5085, 3023, 114, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5086, 3023, 108, 4, DATE '2025-09-12', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5087, 3024, 115, 2, DATE '2025-02-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5088, 3024, 116, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5089, 3024, 111, 4, DATE '2025-09-13', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5090, 3025, 101, 2, DATE '2025-02-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5091, 3025, 102, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5092, 3025, 114, 4, DATE '2025-09-14', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5093, 3025, 103, 5, DATE '2026-02-14', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5094, 3026, 103, 2, DATE '2025-02-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5095, 3026, 104, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5096, 3026, 104, 5, DATE '2026-02-15', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5097, 3026, 101, 4, DATE '2025-09-15', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5098, 3027, 105, 2, DATE '2025-02-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5099, 3027, 106, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5100, 3027, 104, 4, DATE '2025-09-16', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5101, 3028, 107, 2, DATE '2025-02-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5102, 3028, 108, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5103, 3028, 109, 4, DATE '2025-09-17', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5104, 3028, 101, 5, DATE '2026-02-17', 'ENROLLED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5105, 3029, 109, 2, DATE '2025-02-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5106, 3029, 110, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5107, 3029, 111, 4, DATE '2025-09-18', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5108, 3029, 112, 4, DATE '2025-09-18', 'WITHDRAWN')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5109, 3030, 111, 2, DATE '2025-02-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5110, 3030, 112, 4, DATE '2025-09-19', 'COMPLETED')",
        "INSERT INTO UA_REGISTRATION (reg_no, learner_ref, subj_ref, term_ref, reg_dt, reg_state) VALUES (5111, 3030, 113, 4, DATE '2025-09-19', 'COMPLETED')",
    ]),
    ('UA_COURSE_RESULT', [
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5001, 65.10, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5002, 34.30, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5003, 72.40, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5004, 83.70, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5007, 51.60, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5008, 88.80, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5009, 96.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5010, 87.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5011, 86.20, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5012, 91.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5013, 54.70, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5014, 63.80, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5015, 90.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5017, 64.10, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5018, 90.60, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5019, 82.40, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5020, 50.00, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5021, 34.50, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5022, 86.50, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5023, 52.90, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5024, 53.50, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5025, 58.60, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5026, 85.30, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5028, 85.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5029, 93.80, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5030, 82.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5032, 79.70, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5033, 94.00, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5034, 52.70, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5035, 67.70, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5036, 87.50, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5037, 49.10, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5039, 64.50, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5040, 35.40, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5042, 59.10, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5043, 60.20, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5044, 66.30, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5045, 88.80, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5046, 48.80, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5047, 52.80, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5048, 75.50, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5050, 86.30, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5051, 59.10, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5052, 83.40, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5053, 54.70, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5054, 64.60, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5055, 96.60, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5057, 67.30, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5058, 25.00, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5060, 65.90, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5062, 77.20, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5063, 69.80, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5064, 49.80, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5065, 80.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5066, 80.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5067, 92.50, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5068, 55.80, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5069, 48.00, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5070, 87.90, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5072, 86.60, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5073, 84.50, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5074, 91.70, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5075, 60.70, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5076, 33.20, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5078, 56.10, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5079, 60.80, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5080, 77.40, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5081, 87.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5084, 55.00, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5085, 88.90, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5086, 52.00, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5087, 70.60, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5088, 80.30, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5089, 63.50, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5090, 82.10, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5091, 92.80, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5092, 59.90, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5094, 49.10, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5095, 22.60, 'F', 'N')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5097, 64.20, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5098, 76.90, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5099, 80.00, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5100, 71.90, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5101, 87.70, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5102, 90.80, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5103, 57.60, 'E', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5105, 97.30, 'A', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5106, 67.50, 'D', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5107, 87.70, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5109, 89.20, 'B', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5110, 74.50, 'C', 'Y')",
        "INSERT INTO UA_COURSE_RESULT (reg_ref, final_mark, grade_letter, pass_flag) VALUES (5111, 83.80, 'B', 'Y')",
    ]),
    ('UA_TEST_KIND', [
        "INSERT INTO UA_TEST_KIND (kind_no, kind_title) VALUES (1, 'Midterm')",
        "INSERT INTO UA_TEST_KIND (kind_no, kind_title) VALUES (2, 'Practical')",
        "INSERT INTO UA_TEST_KIND (kind_no, kind_title) VALUES (3, 'Final')",
    ]),
    ('UA_TEST', [
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7001, 1, 101, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7002, 2, 101, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7003, 3, 101, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7004, 1, 102, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7005, 2, 102, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7006, 3, 102, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7007, 1, 102, 3, DATE '2025-07-20', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7008, 2, 102, 3, DATE '2025-08-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7009, 3, 102, 3, DATE '2025-08-25', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7010, 1, 106, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7011, 2, 106, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7012, 3, 106, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7013, 1, 103, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7014, 2, 103, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7015, 3, 103, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7016, 1, 104, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7017, 2, 104, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7018, 3, 104, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7019, 1, 109, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7020, 2, 109, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7021, 3, 109, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7022, 1, 105, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7023, 2, 105, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7024, 3, 105, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7025, 1, 106, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7026, 2, 106, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7027, 3, 106, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7028, 1, 112, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7029, 2, 112, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7030, 3, 112, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7031, 1, 107, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7032, 2, 107, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7033, 3, 107, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7034, 1, 108, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7035, 2, 108, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7036, 3, 108, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7037, 1, 115, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7038, 2, 115, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7039, 3, 115, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7040, 1, 109, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7041, 2, 109, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7042, 3, 109, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7043, 1, 110, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7044, 2, 110, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7045, 3, 110, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7046, 1, 102, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7047, 2, 102, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7048, 3, 102, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7049, 1, 111, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7050, 2, 111, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7051, 3, 111, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7052, 1, 112, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7053, 2, 112, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7054, 3, 112, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7055, 1, 105, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7056, 2, 105, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7057, 3, 105, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7058, 1, 113, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7059, 2, 113, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7060, 3, 113, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7061, 1, 114, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7062, 2, 114, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7063, 3, 114, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7064, 1, 108, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7065, 2, 108, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7066, 3, 108, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7067, 1, 115, 1, DATE '2024-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7068, 2, 115, 1, DATE '2024-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7069, 3, 115, 1, DATE '2025-01-10', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7070, 1, 116, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7071, 2, 116, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7072, 3, 116, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7073, 1, 111, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7074, 2, 111, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7075, 3, 111, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7076, 1, 114, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7077, 2, 114, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7078, 3, 114, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7079, 1, 101, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7080, 2, 101, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7081, 3, 101, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7082, 1, 105, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7083, 2, 105, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7084, 3, 105, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7085, 1, 104, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7086, 2, 104, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7087, 3, 104, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7088, 1, 107, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7089, 2, 107, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7090, 3, 107, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7091, 1, 109, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7092, 2, 109, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7093, 3, 109, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7094, 1, 110, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7095, 2, 110, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7096, 3, 110, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7097, 1, 111, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7098, 2, 111, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7099, 3, 111, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7100, 1, 113, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7101, 2, 113, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7102, 3, 113, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7103, 1, 113, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7104, 2, 113, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7105, 3, 113, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7106, 1, 116, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7107, 2, 116, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7108, 3, 116, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7109, 1, 115, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7110, 2, 115, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7111, 3, 115, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7112, 1, 103, 4, DATE '2025-11-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7113, 2, 103, 4, DATE '2025-12-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7114, 3, 103, 4, DATE '2026-01-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7115, 1, 101, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7116, 2, 101, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7117, 3, 101, 2, DATE '2025-06-12', 100.00, 120)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7118, 1, 103, 2, DATE '2025-04-10', 100.00, 60)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7119, 2, 103, 2, DATE '2025-05-05', 100.00, 90)",
        "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, test_dt, max_mark, duration_min) VALUES (7120, 3, 103, 2, DATE '2025-06-12', 100.00, 120)",
    ]),
    ('UA_TEST_MARK', [
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7001, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7002, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7003, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7004, 34.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7005, 38.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7006, 33.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7007, 69.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7008, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7009, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7010, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7011, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3001, 7012, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7013, 48.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7014, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7015, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7016, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7017, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7018, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7019, 98.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7020, 97.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3002, 7021, 95.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7022, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7023, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7024, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7025, 78.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7026, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7027, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7028, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7029, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3003, 7030, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7031, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7032, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7033, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7034, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7035, 73.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7036, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7037, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7038, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3004, 7039, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7040, 72.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7041, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7042, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7043, 95.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7044, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7045, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7046, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7047, 85.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3005, 7048, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7049, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7050, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7051, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7052, 39.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7053, 44.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7054, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7028, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7029, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7030, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7055, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7056, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3006, 7057, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7058, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7059, 44.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7060, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7061, 64.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7062, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7063, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7064, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7065, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3007, 7066, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7067, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7068, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7069, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7070, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7071, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7072, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7073, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7074, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3008, 7075, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7001, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7002, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7003, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7004, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7005, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7006, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7076, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7077, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3009, 7078, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7013, 71.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7014, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7015, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7016, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7017, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7018, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7079, 53.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7080, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3010, 7081, 44.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7082, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7083, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7084, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7010, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7011, 35.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7012, 40.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7085, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7086, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3011, 7087, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7088, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7089, 56.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7090, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7064, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7065, 67.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7066, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7019, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7020, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3012, 7021, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7091, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7092, 49.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7093, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7094, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7095, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7096, 49.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7073, 73.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7074, 78.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3013, 7075, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7097, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7098, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7099, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7028, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7029, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7030, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7100, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7101, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3014, 7102, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7103, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7104, 53.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7105, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7076, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7077, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7078, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7106, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7107, 100.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3015, 7108, 98.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7109, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7110, 69.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7111, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7106, 24.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7107, 19.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7108, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7112, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7113, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3016, 7114, 71.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7115, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7116, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7117, 72.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7046, 72.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7047, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7048, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7010, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7011, 49.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3017, 7012, 47.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7118, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7119, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7120, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7085, 78.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7086, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7087, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7019, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7020, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3018, 7021, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7082, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7083, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7084, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7010, 47.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7011, 42.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7012, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7028, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7029, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3019, 7030, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7088, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7089, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7090, 85.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7064, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7065, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7066, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7037, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7038, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3020, 7039, 98.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7091, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7092, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7093, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7094, 27.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7095, 38.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7096, 35.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7046, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7047, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3021, 7048, 51.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7097, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7098, 60.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7099, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7028, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7029, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7030, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7055, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7056, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3022, 7057, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7103, 47.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7104, 57.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7105, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7076, 87.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7077, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7078, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7064, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7065, 54.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3023, 7066, 50.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7109, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7110, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7111, 76.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7106, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7107, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7108, 82.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7073, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7074, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3024, 7075, 61.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7115, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7116, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7117, 86.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7046, 94.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7047, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7048, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7076, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7077, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3025, 7078, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7118, 45.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7119, 48.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7120, 52.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7085, 20.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7086, 28.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7087, 22.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7079, 63.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7080, 64.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3026, 7081, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7082, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7083, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7084, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7010, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7011, 85.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7012, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7085, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7086, 68.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3027, 7087, 77.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7088, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7089, 96.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7090, 83.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7064, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7065, 93.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7066, 91.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7019, 59.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7020, 62.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3028, 7021, 55.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7091, 99.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7092, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7093, 100.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7094, 65.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7095, 75.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7096, 66.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7073, 81.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7074, 92.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3029, 7075, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7097, 88.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7098, 89.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7099, 90.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7028, 84.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7029, 74.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7030, 69.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7100, 80.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7101, 79.00)',
        'INSERT INTO UA_TEST_MARK (learner_ref, test_ref, mark) VALUES (3030, 7102, 88.00)',
    ]),
    ('UA_PROF_TRANSFER', [
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (1, 2009, 1, 2, DATE '2026-01-15', 1002)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (2, 2010, 2, 3, DATE '2026-02-01', 1001)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (3, 2011, 3, 4, DATE '2026-02-20', 1003)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (4, 2012, 4, 1, DATE '2026-03-10', 1004)",
        "INSERT INTO UA_PROF_TRANSFER (transfer_no, prof_ref, from_dept, to_dept, transfer_dt, approved_by) VALUES (5, 2009, 2, 3, DATE '2026-03-25', 1005)",
    ]),
    ('UA_PROFESSOR (تطبيق نقل الأساتذة)', [
        'UPDATE UA_PROFESSOR SET dept_ref = 2 WHERE prof_no = 2009',
        'UPDATE UA_PROFESSOR SET dept_ref = 3 WHERE prof_no = 2010',
        'UPDATE UA_PROFESSOR SET dept_ref = 4 WHERE prof_no = 2011',
        'UPDATE UA_PROFESSOR SET dept_ref = 1 WHERE prof_no = 2012',
        'UPDATE UA_PROFESSOR SET dept_ref = 3 WHERE prof_no = 2009',
    ]),
]

# ==========================================================================
#  المنظار: جميع الطلاب الذين لديهم علامة نهائية في 2025 مرتبين تنازلياً
# ==========================================================================
VIEW_SQL = f"""CREATE OR REPLACE VIEW {VIEW_NAME} AS
SELECT p.first_name || ' ' || p.second_name || ' ' || p.last_name AS student_name,
       s.subj_title   AS course_name,
       r.final_mark   AS final_mark,
       r.grade_letter AS grade_letter
  FROM UA_COURSE_RESULT r
  JOIN UA_REGISTRATION g ON g.reg_no     = r.reg_ref
  JOIN UA_LEARNER      l ON l.learner_no = g.learner_ref
  JOIN UA_PERSON       p ON p.person_no  = l.learner_no
  JOIN UA_SUBJECT      s ON s.subj_no    = g.subj_ref
  JOIN UA_TERM         t ON t.term_no    = g.term_ref
 WHERE t.term_year = 2025
 ORDER BY r.final_mark DESC"""

VIEW_SELECT = (f"SELECT student_name, course_name, final_mark, grade_letter "
               f"FROM {VIEW_NAME} ORDER BY final_mark DESC, student_name")

# ==========================================================================
#  القادح: منع إدخال امتحان بتاريخ أقدم من تاريخ اليوم
# ==========================================================================
TRIGGER_SQL = f"""CREATE OR REPLACE TRIGGER {TRIGGER_NAME}
BEFORE INSERT ON UA_TEST
FOR EACH ROW
BEGIN
  IF :NEW.test_dt < TRUNC(SYSDATE) THEN
    RAISE_APPLICATION_ERROR(-20001,
      'Invalid exam date ' || TO_CHAR(:NEW.test_dt, 'YYYY-MM-DD') ||
      ': it is earlier than the current date ' ||
      TO_CHAR(SYSDATE, 'YYYY-MM-DD') || '. Insert rejected.');
  END IF;
END;"""


# ==========================================================================
#  ألوان وخطوط إضافية للتصميم الجديد
# ==========================================================================
SIDEBAR_SIDE = "right"        # "right" للواجهة العربية، أو "left" إن فضّلت اليسار
SB_BG = "#12263F"
SB_HOVER = "#193553"
SB_ACTIVE = "#1F4468"
SB_FG = "#C8D6E5"
SB_FG_ACTIVE = "#FFFFFF"
SB_MUTED = "#8FA6BE"

FONT_NAV = ("Tahoma", 11)
FONT_NAV_BOLD = ("Tahoma", 11, "bold")
FONT_ICON = ("Segoe UI Symbol", 13)
FONT_PAGE_TITLE = ("Tahoma", 17, "bold")
FONT_SMALL = ("Tahoma", 9)
FONT_STAT = ("Tahoma", 26, "bold")

# ==========================================================================
#  أسماء عربية للجداول والحقول (يرى المستخدم اسم الحقل وليس نوعه)
# ==========================================================================
TABLE_LABELS = {
    "UA_PERSON": "الأشخاص",
    "UA_ADMIN_STAFF": "الموظفون الإداريون",
    "UA_FACULTY": "الكليات",
    "UA_DEPT": "الأقسام",
    "UA_PROFESSOR": "أعضاء الهيئة التدريسية",
    "UA_LEARNER": "الطلاب",
    "UA_SUBJECT": "المقررات",
    "UA_SUBJECT_REQ": "المتطلبات السابقة للمقررات",
    "UA_TERM": "الفصول الدراسية",
    "UA_TEACH_ASSIGN": "تدريس المقررات",
    "UA_REGISTRATION": "تسجيل الطلاب في المقررات",
    "UA_COURSE_RESULT": "النتائج النهائية",
    "UA_TEST_KIND": "أنواع الامتحانات",
    "UA_TEST": "الامتحانات",
    "UA_TEST_MARK": "علامات الامتحانات",
    "UA_PROF_TRANSFER": "نقل أعضاء الهيئة بين الأقسام",
}

COLUMN_LABELS = {
    "PERSON_NO": "الرقم الجامعي",
    "FIRST_NAME": "الاسم الأول",
    "SECOND_NAME": "الاسم الثاني",
    "LAST_NAME": "الكنية",
    "BIRTH_DT": "تاريخ الميلاد",
    "HOME_ADDR": "العنوان",
    "PHONE_NO": "رقم الهاتف",
    "ACC_STATUS": "حالة الحساب",
    "ACC_STATUS_DT": "تاريخ تغيير الحالة",
    "ACC_STATUS_REASON": "سبب تغيير الحالة",
    "ACC_STATUS_BY": "رقم الموظف المعتمد للحالة",
    "STAFF_NO": "رقم الموظف",
    "JOB_TITLE": "المسمى الوظيفي",
    "HIRE_DT": "تاريخ التعيين",
    "EMAIL": "البريد الإلكتروني",
    "FAC_NO": "رقم الكلية",
    "FAC_TITLE": "اسم الكلية",
    "FAC_PLACE": "موقع الكلية",
    "DEPT_NO": "رقم القسم",
    "DEPT_TITLE": "اسم القسم",
    "FAC_REF": "رقم الكلية",
    "CHAIR_REF": "رقم رئيس القسم",
    "STUDY_YEARS": "عدد سنوات الدراسة",
    "PROF_NO": "رقم عضو الهيئة التدريسية",
    "MONTHLY_PAY": "الراتب الشهري",
    "DEPT_REF": "رقم القسم",
    "HIRED_BY": "رقم الموظف المعيِّن",
    "LEARNER_NO": "الرقم الجامعي للطالب",
    "ENROLL_DT": "تاريخ التسجيل في الجامعة",
    "ADMITTED_BY": "رقم الموظف القابل للطالب",
    "SUBJ_NO": "رقم المقرر",
    "SUBJ_TITLE": "اسم المقرر",
    "CREDIT_HRS": "الساعات المعتمدة",
    "SUBJ_DESC": "وصف المقرر",
    "SUBJ_REF": "رقم المقرر",
    "REQ_REF": "رقم المقرر السابق (المتطلب)",
    "TERM_NO": "رقم الفصل",
    "TERM_TITLE": "اسم الفصل",
    "TERM_YEAR": "السنة الدراسية",
    "PROF_REF": "رقم عضو الهيئة التدريسية",
    "TERM_REF": "رقم الفصل",
    "REG_NO": "رقم التسجيل",
    "LEARNER_REF": "رقم الطالب",
    "REG_DT": "تاريخ التسجيل",
    "REG_STATE": "حالة التسجيل",
    "REG_REF": "رقم التسجيل",
    "FINAL_MARK": "العلامة النهائية",
    "GRADE_LETTER": "التقدير",
    "PASS_FLAG": "نتيجة المقرر",
    "KIND_NO": "رقم نوع الامتحان",
    "KIND_TITLE": "نوع الامتحان",
    "TEST_NO": "رقم الامتحان",
    "KIND_REF": "رقم نوع الامتحان",
    "TEST_DT": "تاريخ الامتحان",
    "MAX_MARK": "الدرجة العظمى",
    "DURATION_MIN": "مدة الامتحان (دقيقة)",
    "TEST_REF": "رقم الامتحان",
    "MARK": "العلامة",
    "TRANSFER_NO": "رقم عملية النقل",
    "FROM_DEPT": "رقم القسم المنقول منه",
    "TO_DEPT": "رقم القسم المنقول إليه",
    "TRANSFER_DT": "تاريخ النقل",
    "APPROVED_BY": "رقم الموظف المعتمد",
}

# حقول ذات خيارات ثابتة: (القيمة المخزنة, النص الظاهر)
CHOICES = {
    "ACC_STATUS": [("ACTIVE", "فعّال"), ("SUSPENDED", "موقوف"),
                   ("DISMISSED", "مفصول"), ("WITHDRAWN", "منسحب")],
    "REG_STATE": [("ENROLLED", "مسجّل"), ("COMPLETED", "مكتمل"),
                  ("WITHDRAWN", "منسحب")],
    "PASS_FLAG": [("Y", "ناجح"), ("N", "راسب")],
}

FRIENDLY_ERRORS = {
    1: "القيمة مكررة: يوجد سجل بنفس المفتاح أو بنفس القيمة الفريدة.",
    1400: "يوجد حقل إلزامي فارغ.",
    1407: "يوجد حقل إلزامي فارغ.",
    1438: "الرقم المدخل أكبر من الدقة المسموحة للحقل.",
    1017: "اسم المستخدم أو كلمة المرور غير صحيحة.",
    942: "الجدول غير موجود. أنشئ الجداول أولاً من صفحة «الجداول والقيود».",
    2290: "القيمة المدخلة لا تحقق شرط القيد المعرّف على الجدول.",
    2291: "القيمة المرتبطة غير موجودة في الجدول الأب (مفتاح أجنبي غير صحيح).",
    2292: "لا يمكن الحذف لأن السجل مرتبط بسجلات في جداول أخرى.",
    12541: "تعذّر الوصول إلى الخادم. تحقق من العنوان والمنفذ ومن تشغيل مستمع الاتصال.",
    12899: "القيمة المدخلة أطول من الحد المسموح للحقل.",
}


def col_label(name):
    return COLUMN_LABELS.get(name.upper(), name)


def choice_to_text(col, code):
    for c, t in CHOICES.get(col.upper(), []):
        if c == code:
            return t
    return code


def choice_to_code(col, text):
    for c, t in CHOICES.get(col.upper(), []):
        if t == text:
            return c
    return text


# ==========================================================================
#  دوال مساعدة
# ==========================================================================
def format_db_error(exc):
    """رسالة خطأ مقروءة: شرح عربي مختصر ثم نص Oracle الأصلي."""
    if isinstance(exc, oracledb.DatabaseError) and exc.args:
        err = exc.args[0]
        msg = str(getattr(err, "message", err))
        lines = [ln for ln in msg.splitlines()
                 if ln.strip() and "ORA-06512" not in ln]
        raw = "\n".join(lines) if lines else msg
        friendly = FRIENDLY_ERRORS.get(getattr(err, "code", 0))
        if friendly is None and ("DPY-6005" in msg or "DPY-4" in msg):
            friendly = "تعذّر الاتصال بالخادم. تحقق من عنوان الخادم ومن تشغيل قاعدة البيانات."
        return f"{friendly}\n\n{raw}" if friendly else raw
    return str(exc)


def oracle_code(exc):
    if isinstance(exc, oracledb.DatabaseError) and exc.args:
        return getattr(exc.args[0], "code", 0)
    return 0


def convert_value(text, data_type):
    """تحويل نص الحقل إلى النوع المناسب لـ Oracle."""
    t = text.strip()
    if t == "":
        return None
    dt = data_type.upper()
    if dt.startswith("DATE") or dt.startswith("TIMESTAMP"):
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y/%m/%d"):
            try:
                return datetime.strptime(t, fmt)
            except ValueError:
                continue
        raise ValueError(f"صيغة التاريخ غير صحيحة «{t}». اكتبه هكذا: 2025-09-01")
    if dt == "NUMBER":
        try:
            return int(t)
        except ValueError:
            try:
                return float(t)
            except ValueError:
                raise ValueError(f"القيمة «{t}» ليست رقماً صحيحاً")
    return t


def fmt_cell(v):
    if v is None:
        return ""
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def display_value(col, v):
    """القيمة كما تظهر في الجداول (الخيارات الثابتة تُعرض بالعربية)."""
    if col.upper() in CHOICES and v is not None:
        return choice_to_text(col, v)
    return fmt_cell(v)


def make_text(parent, height=8, mono=True, wrap="none"):
    """Text مع شريطي تمرير داخل Frame. يعيد (frame, text)."""
    frame = ttk.Frame(parent)
    txt = tk.Text(frame, height=height, wrap=wrap, relief="flat", bd=0,
                  font=FONT_MONO if mono else FONT_UI, bg="white", fg=CLR_TEXT,
                  padx=8, pady=6)
    vsb = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
    hsb = ttk.Scrollbar(frame, orient="horizontal", command=txt.xview)
    txt.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    txt.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, txt


def make_tree(parent, columns, headings=None, widths=None):
    """Treeview مع شريطي تمرير داخل Frame. يعيد (frame, tree)."""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
    vsb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    hsb = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
    tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    hsb.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    tree.tag_configure("odd", background=CLR_ROW_ALT)
    tree.tag_configure("even", background="white")
    for i, c in enumerate(columns):
        tree.heading(c, text=(headings[i] if headings else c))
        tree.column(c, width=(widths[i] if widths else 110), anchor="center")
    return frame, tree


def fill_tree(tree, columns, rows, headings=None, widths=None):
    """تعبئة Treeview. rows: قوائم نصوص جاهزة للعرض.
    عرض كل عمود يناسب عنوانه ومحتواه، وإن زادت الأعمدة عن النافذة يظهر شريط التمرير الأفقي."""
    tree.delete(*tree.get_children())
    tree["columns"] = columns
    total = 0
    sample = rows[:200]
    for i, c in enumerate(columns):
        head = headings[i] if headings else c
        if widths:
            w = widths[i]
        else:
            longest = max([len(str(r[i])) for r in sample] + [0])
            w = max(len(str(head)) * 12 + 36, longest * 9 + 28, 90)
            w = min(w, 340)
        total += w
        tree.heading(c, text=head)
        tree.column(c, width=w, minwidth=70, anchor="center", stretch=False)
    if total < 950:                       # أعمدة قليلة: وزّعها على كامل العرض
        for c in columns:
            tree.column(c, stretch=True)
    for n, row in enumerate(rows):
        tree.insert("", "end", iid=str(n), values=list(row),
                    tags=("odd" if n % 2 else "even",))


def card(parent, **kw):
    """بطاقة بيضاء بحدّ خفيف."""
    return tk.Frame(parent, bg="white", highlightbackground="#D5DEE8",
                    highlightthickness=1, **kw)


# ==========================================================================
#  مخطط أعمدة أفقي بسيط (مرسوم على Canvas دون مكتبات إضافية)
# ==========================================================================
class BarChart(tk.Canvas):
    def __init__(self, parent, title, color, height=240):
        super().__init__(parent, bg="white", highlightthickness=0, height=height)
        self.title = title
        self.color = color
        self.data = []
        self.bind("<Configure>", lambda e: self.redraw())

    def set_data(self, data):
        self.data = list(data)
        self.redraw()

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60:
            return
        self.create_text(w - 14, 14, text=self.title, anchor="ne", font=FONT_BOLD,
                         fill=CLR_HEADER)
        if not self.data:
            self.create_text(w / 2, h / 2, text="لا توجد بيانات", fill="#8896A5",
                             font=FONT_UI)
            return
        top, bottom = 46, h - 10
        n = len(self.data)
        row_h = min(34.0, (bottom - top) / n)
        label_w = int(min(150, w * 0.42))
        x_end = w - 14 - label_w - 8             # بداية الأعمدة من اليمين
        span = max(x_end - 46, 20)
        peak = max(v for _, v in self.data) or 1
        for i, (lab, val) in enumerate(self.data):
            y = top + i * row_h
            length = span * (val / peak)
            self.create_rectangle(x_end - length, y + 4, x_end, y + row_h - 5,
                                  fill=self.color, outline="")
            text = str(lab)
            if len(text) > 22:
                text = text[:21] + "…"
            self.create_text(w - 14, y + row_h / 2, text=text, anchor="e",
                             font=("Tahoma", 9), fill=CLR_TEXT)
            self.create_text(x_end - length - 6, y + row_h / 2, text=fmt_cell(val),
                             anchor="e", font=("Tahoma", 9, "bold"), fill=CLR_HEADER)


# ==========================================================================
#  مؤشر الاتصال: الجزء العربي والجزء الإنجليزي في عنصرين منفصلين
#  حتى لا تنعكس الكلمات المختلطة
# ==========================================================================
class ConnIndicator(tk.Frame):
    def __init__(self, parent, bg, ok_fg, bad_fg, font):
        super().__init__(parent, bg=bg)
        self.ok_fg, self.bad_fg = ok_fg, bad_fg
        self.dot = tk.Label(self, text="●", bg=bg, fg=bad_fg, font=font)
        self.dot.pack(side="right")
        self.ar = tk.Label(self, text="غير متصل", bg=bg, fg=bad_fg, font=font)
        self.ar.pack(side="right", padx=(4, 8))
        self.en = tk.Label(self, text="", bg=bg, fg=ok_fg, font=font)
        self.en.pack(side="right")

    def set(self, ok, detail=""):
        color = self.ok_fg if ok else self.bad_fg
        self.dot.config(fg=color)
        self.ar.config(text="متصل" if ok else "غير متصل", fg=color)
        self.en.config(text=detail if ok else "", fg=color)


# ==========================================================================
#  نافذة إضافة / تعديل سجل (حقول بأسماء مفهومة)
# ==========================================================================
class RecordDialog(tk.Toplevel):
    def __init__(self, app, table, meta, initial, on_save):
        super().__init__(app)
        self.app = app
        self.table = table
        self.cols, self.pk = meta
        self.mode = "add" if initial is None else "edit"
        self.on_save = on_save
        self.vars = {}
        self.configure(bg=CLR_BG)
        verb = "إضافة سجل جديد" if self.mode == "add" else "تعديل السجل"
        self.title(f"{verb} - {TABLE_LABELS.get(table, table)}")
        self.transient(app)
        self.resizable(False, False)

        head = tk.Frame(self, bg=CLR_HEADER)
        head.pack(fill="x")
        tk.Label(head, text=f"{verb}  |  {TABLE_LABELS.get(table, table)}",
                 font=FONT_BOLD, bg=CLR_HEADER, fg="white", anchor="e",
                 padx=16, pady=10).pack(fill="x")

        body = tk.Frame(self, bg=CLR_BG)
        body.pack(padx=16, pady=12)
        per_row = 2 if len(self.cols) > 5 else 1
        defaulted = DEFAULTED_COLUMNS.get(table, [])
        self.first_widget = None

        for i, (name, dtype, nullable) in enumerate(self.cols):
            r, c = divmod(i, per_row)
            block = tk.Frame(body, bg=CLR_BG)
            block.grid(row=r, column=per_row - 1 - c, padx=10, pady=5, sticky="ne")
            required = nullable == "N" and name not in defaulted
            tk.Label(block, text=col_label(name) + (" *" if required else ""),
                     bg=CLR_BG, font=FONT_BOLD, anchor="e").pack(fill="x")
            var = tk.StringVar()
            if name in CHOICES:
                w = ttk.Combobox(block, textvariable=var, state="readonly", width=32,
                                 values=[t for _, t in CHOICES[name]], justify="right")
            else:
                w = ttk.Entry(block, textvariable=var, width=35, justify="right")
            w.pack(fill="x")
            hint = ""
            if dtype.upper().startswith("DATE"):
                hint = "مثال: 2025-09-01"
            elif self.mode == "add" and name in defaulted:
                hint = "اتركه فارغاً لاستخدام القيمة الافتراضية"
            if hint:
                tk.Label(block, text=hint, bg=CLR_BG, fg="#7A8896", font=("Tahoma", 8),
                         anchor="e").pack(fill="x")
            self.vars[name] = var
            if self.mode == "edit":
                v = initial.get(name)
                if name in CHOICES and v is not None:
                    var.set(choice_to_text(name, v))
                else:
                    var.set(fmt_cell(v))
                if name in self.pk:
                    w.state(["disabled"])
            if self.first_widget is None and not (self.mode == "edit" and name in self.pk):
                self.first_widget = w

        btns = tk.Frame(self, bg=CLR_BG)
        btns.pack(fill="x", padx=16, pady=(0, 14))
        ttk.Button(btns, text="حفظ", style="Accent.TButton",
                   command=self._save).pack(side="right", padx=4)
        ttk.Button(btns, text="إلغاء", command=self.destroy).pack(side="right", padx=4)

        self.bind("<Escape>", lambda e: self.destroy())
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_width()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        self.wait_visibility()
        self.grab_set()
        if self.first_widget is not None:
            self.first_widget.focus_set()

    def collect(self):
        """قراءة القيم والتحقق منها. يعيد dict (اسم الحقل -> القيمة) أو None."""
        defaulted = DEFAULTED_COLUMNS.get(self.table, [])
        out = {}
        for name, dtype, nullable in self.cols:
            raw = self.vars[name].get().strip()
            if name in CHOICES and raw:
                raw = choice_to_code(name, raw)
            if raw == "":
                if self.mode == "add" and name in defaulted:
                    continue                       # يأخذ Oracle القيمة الافتراضية
                if nullable == "N":
                    messagebox.showerror("بيانات ناقصة",
                                         f"الحقل «{col_label(name)}» إلزامي.", parent=self)
                    return None
                out[name] = None
                continue
            try:
                out[name] = convert_value(raw, dtype)
            except ValueError as e:
                messagebox.showerror("بيانات غير صحيحة",
                                     f"الحقل «{col_label(name)}»:\n{e}", parent=self)
                return None
        return out

    def _save(self):
        vals = self.collect()
        if vals is not None:
            self.on_save(vals, self)


# ==========================================================================
#  التطبيق الرئيسي
# ==========================================================================
class EduProApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("EduPro  |  نظام شؤون الجامعة")
        self.geometry("1280x800")
        self.minsize(1080, 700)
        self.configure(bg=CLR_BG)

        self.creds = None
        self._q = queue.Queue()
        self.meta = {}               # table -> (columns, pk_columns)
        self.data_cols = []
        self.data_rows = []
        self.data_shown = {}         # iid -> الصف الخام
        self.last_test_no = None
        self.pages = {}
        self.nav = {}
        self.page_titles = {}
        self.sub_items = {}
        self.current_tbl = None

        self._setup_style()
        self._build_layout()
        self.show_page("settings")
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.after(100, self._poll_queue)

    def _on_wheel(self, e):
        """تمرير بعجلة الماوس للقائمة الفرعية أو للصفحة الرئيسية."""
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        step = -1 if e.delta > 0 else 1
        while w is not None:
            if w is getattr(self, "menu_canvas", None):
                w.yview_scroll(step, "units")
                return
            if w is getattr(self, "home_canvas", None):
                w.yview_scroll(step, "units")
                return
            if isinstance(w, (ttk.Treeview, tk.Text)):
                return
            w = getattr(w, "master", None)

    # ------------------------------------------------------------------
    #  الأنماط
    # ------------------------------------------------------------------
    def _setup_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(".", font=FONT_UI, background=CLR_BG, foreground=CLR_TEXT)
        st.configure("TFrame", background=CLR_BG)
        st.configure("TLabel", background=CLR_BG, foreground=CLR_TEXT)
        st.configure("TPanedwindow", background=CLR_BG)
        st.configure("Card.TLabelframe", background=CLR_BG, bordercolor="#C9D5E1")
        st.configure("Card.TLabelframe.Label", background=CLR_BG,
                     foreground=CLR_HEADER, font=FONT_BOLD)
        st.configure("TButton", font=FONT_UI, padding=(12, 6))
        st.configure("Accent.TButton", font=FONT_BOLD, padding=(14, 7),
                     background=CLR_ACCENT, foreground="white", borderwidth=0)
        st.map("Accent.TButton",
               background=[("active", CLR_ACCENT_DARK), ("disabled", "#9DB4C2")])
        st.configure("Danger.TButton", font=FONT_BOLD, padding=(14, 7),
                     background=CLR_ERR, foreground="white", borderwidth=0)
        st.map("Danger.TButton", background=[("active", "#8C1D18")])
        st.configure("Treeview", rowheight=28, font=FONT_UI,
                     background="white", fieldbackground="white", borderwidth=0)
        st.configure("Treeview.Heading", font=FONT_BOLD, background=CLR_HEADER,
                     foreground="white", padding=7)
        st.map("Treeview.Heading", background=[("active", CLR_ACCENT_DARK)])
        st.map("Treeview", background=[("selected", CLR_ACCENT)],
               foreground=[("selected", "white")])
        st.configure("TEntry", padding=5)
        st.configure("TCombobox", padding=5)

    # ------------------------------------------------------------------
    #  الهيكل: قائمة جانبية + منطقة المحتوى + شريط الحالة
    # ------------------------------------------------------------------
    def _build_layout(self):
        content_side = "left" if SIDEBAR_SIDE == "right" else "right"
        self.sidebar = tk.Frame(self, bg=SB_BG, width=250)
        self.sidebar.pack(side=SIDEBAR_SIDE, fill="y")
        self.sidebar.pack_propagate(False)

        main = tk.Frame(self, bg=CLR_BG)
        main.pack(side=content_side, fill="both", expand=True)

        # شريط الحالة
        bar = tk.Frame(main, bg="#DCE6F0")
        bar.pack(side="bottom", fill="x")
        self.lbl_status = tk.Label(bar, text="جاهز.", anchor="e", bg="#DCE6F0",
                                   fg=CLR_TEXT, font=FONT_UI)
        self.lbl_status.pack(side="right", padx=14, pady=5)
        self.bar_conn = ConnIndicator(bar, "#DCE6F0", CLR_OK, CLR_ERR, FONT_BOLD)
        self.bar_conn.pack(side="left", padx=14, pady=3)

        self.content = tk.Frame(main, bg=CLR_BG)
        self.content.pack(fill="both", expand=True)

        self._build_sidebar()
        self._build_page_home()
        self._build_page_setup()
        self._build_page_data()
        self._build_page_view()
        self._build_page_trigger()
        self._build_page_settings()

    def _build_sidebar(self):
        logo = tk.Frame(self.sidebar, bg=SB_BG)
        logo.pack(fill="x", pady=(22, 18), padx=18)
        tk.Label(logo, text="EduPro", font=("Tahoma", 22, "bold"), bg=SB_BG,
                 fg="white", anchor="e").pack(fill="x")
        tk.Label(logo, text="نظام إدارة شؤون الجامعة", font=FONT_SMALL, bg=SB_BG,
                 fg=SB_MUTED, anchor="e").pack(fill="x")
        tk.Frame(self.sidebar, bg="#24405F", height=1).pack(fill="x", padx=14, pady=(0, 10))

        items = [
            ("home", "⌂", "الرئيسية"),
            ("setup", "▤", "الجداول والقيود"),
            ("data", "☷", "إدارة البيانات"),
            ("view", "★", "نتائج 2025 (المنظار)"),
            ("trigger", "⚑", "اختبار القادح"),
        ]
        for key, icon, text in items:
            if key == "data":
                self._nav_item(self.sidebar, key, icon, text,
                               command=self.toggle_data_menu, arrow=True)
                self._build_data_menu()
            else:
                self._nav_item(self.sidebar, key, icon, text)

        tk.Frame(self.sidebar, bg=SB_BG).pack(fill="both", expand=True)

        # حالة الاتصال + الإعدادات في الأسفل
        tk.Frame(self.sidebar, bg="#24405F", height=1).pack(fill="x", padx=14)
        self.sb_conn = ConnIndicator(self.sidebar, SB_BG, "#7EE2A8", "#FF9A92", FONT_SMALL)
        self.sb_conn.pack(fill="x", padx=20, pady=(10, 2))
        self._nav_item(self.sidebar, "settings", "⚙", "الإعدادات")
        tk.Frame(self.sidebar, bg=SB_BG, height=10).pack()

    def _nav_item(self, parent, key, icon, text, command=None, arrow=False):
        row = tk.Frame(parent, bg=SB_BG, cursor="hand2")
        row.pack(fill="x", pady=1)
        bar = tk.Frame(row, bg=SB_BG, width=4)
        bar.pack(side="right", fill="y")
        ic = tk.Label(row, text=icon, font=FONT_ICON, bg=SB_BG, fg=SB_FG, width=3)
        ic.pack(side="right", pady=11)
        tx = tk.Label(row, text=text, font=FONT_NAV, bg=SB_BG, fg=SB_FG, anchor="e")
        tx.pack(side="right", fill="x", expand=True, padx=(10, 4))
        arr = None
        if arrow:
            arr = tk.Label(row, text="▸", font=FONT_SMALL, bg=SB_BG, fg=SB_MUTED)
            arr.pack(side="left", padx=(14, 0))
        self.nav[key] = {"row": row, "bar": bar, "icon": ic, "text": tx, "arrow": arr}
        action = command if command else (lambda k=key: self.show_page(k))

        def enter(_e):
            if self.current_page != key:
                self._paint_nav(key, SB_HOVER, SB_FG_ACTIVE, SB_BG)

        def leave(_e):
            if self.current_page != key:
                self._paint_nav(key, SB_BG, SB_FG, SB_BG)

        for w in [row, ic, tx] + ([arr] if arr else []):
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
            w.bind("<Button-1>", lambda _e, f=action: f())

    # ---------- القائمة الفرعية لإدارة البيانات (أزرار الجداول) ----------
    data_menu_open = False

    def _build_data_menu(self):
        self.data_menu = tk.Frame(self.sidebar, bg=SB_BG)
        cv = tk.Canvas(self.data_menu, bg=SB_BG, highlightthickness=0, height=250)
        sb = ttk.Scrollbar(self.data_menu, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        inner = tk.Frame(cv, bg=SB_BG)
        win = cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        sb.pack(side="left", fill="y")
        cv.pack(side="right", fill="both", expand=True)

        self.menu_canvas = cv

        for t in TABLES:
            lbl = tk.Label(inner, text=TABLE_LABELS[t], font=("Tahoma", 10), bg=SB_BG,
                           fg=SB_FG, anchor="e", padx=(34), pady=6, cursor="hand2")
            lbl.pack(fill="x")
            self.sub_items[t] = lbl
            lbl.bind("<Enter>", lambda e, tb=t: self._paint_sub(tb, hover=True))
            lbl.bind("<Leave>", lambda e, tb=t: self._paint_sub(tb))
            lbl.bind("<Button-1>", lambda e, tb=t: self.select_table(tb))

    def _paint_sub(self, t, hover=False):
        lbl = self.sub_items[t]
        if t == self.current_tbl:
            lbl.config(bg=SB_ACTIVE, fg=SB_FG_ACTIVE, font=("Tahoma", 10, "bold"))
        elif hover:
            lbl.config(bg=SB_HOVER, fg=SB_FG_ACTIVE, font=("Tahoma", 10))
        else:
            lbl.config(bg=SB_BG, fg=SB_FG, font=("Tahoma", 10))

    def toggle_data_menu(self):
        arrow = self.nav["data"]["arrow"]
        if self.data_menu_open:
            self.data_menu.pack_forget()
            self.data_menu_open = False
            arrow.config(text="▸")
        else:
            self.data_menu.pack(fill="x", after=self.nav["data"]["row"])
            self.data_menu_open = True
            arrow.config(text="▾")
            self.show_page("data")

    def select_table(self, t):
        if not self.require_connection():
            return
        self.current_tbl = t
        self.data_cols, self.data_rows, self.data_shown = [], [], {}
        self.tree_data.delete(*self.tree_data.get_children())
        self.v_search.set("")
        self.page_titles["data"].config(text=TABLE_LABELS[t])
        for tb in self.sub_items:
            self._paint_sub(tb)
        self.show_page("data")
        self.data_refresh()

    current_page = None

    def _paint_nav(self, key, bg, fg, bar_color):
        n = self.nav[key]
        n["row"].config(bg=bg)
        n["icon"].config(bg=bg, fg=fg)
        n["text"].config(bg=bg, fg=fg)
        n["bar"].config(bg=bar_color)
        if n.get("arrow"):
            n["arrow"].config(bg=bg)

    def show_page(self, key):
        for p in self.pages.values():
            p.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        self.current_page = key
        for k in self.nav:
            if k == key:
                self._paint_nav(k, SB_ACTIVE, SB_FG_ACTIVE, "#4FC3E8")
                self.nav[k]["text"].config(font=FONT_NAV_BOLD)
            else:
                self._paint_nav(k, SB_BG, SB_FG, SB_BG)
                self.nav[k]["text"].config(font=FONT_NAV)
        if key == "home" and self.creds:
            self.home_refresh()

    def _page(self, key, title, subtitle):
        page = tk.Frame(self.content, bg=CLR_BG)
        head = tk.Frame(page, bg=CLR_BG)
        head.pack(fill="x", padx=26, pady=(20, 10))
        lbl_title = tk.Label(head, text=title, font=FONT_PAGE_TITLE, bg=CLR_BG,
                             fg=CLR_HEADER, anchor="e")
        lbl_title.pack(fill="x")
        self.page_titles[key] = lbl_title
        tk.Label(head, text=subtitle, font=FONT_SMALL, bg=CLR_BG, fg="#6B7C8C",
                 anchor="e").pack(fill="x")
        body = tk.Frame(page, bg=CLR_BG)
        body.pack(fill="both", expand=True, padx=26, pady=(0, 16))
        self.pages[key] = page
        return body

    # ------------------------------------------------------------------
    #  الخيوط الخلفية
    # ------------------------------------------------------------------
    def set_status(self, msg, kind="info"):
        color = {"info": CLR_TEXT, "ok": CLR_OK, "err": CLR_ERR,
                 "warn": CLR_WARN}.get(kind, CLR_TEXT)
        self.lbl_status.config(text=msg, fg=color)

    def run_bg(self, work, done, busy="جارٍ التنفيذ...", on_error=None):
        """تنفيذ work() في خيط منفصل ثم done(result) في خيط الواجهة.
        on_error(exc) تعيد True لمنع ظهور نافذة الخطأ."""
        self.set_status(busy, "warn")
        self.config(cursor="watch")

        def target():
            try:
                self._q.put((done, work(), None, on_error))
            except Exception as exc:  # noqa
                self._q.put((done, None, exc, on_error))

        threading.Thread(target=target, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                done, result, exc, on_error = self._q.get_nowait()
                self.config(cursor="")
                if exc is not None:
                    msg = format_db_error(exc)
                    self.set_status("فشلت العملية: " + msg.splitlines()[0], "err")
                    handled = on_error(exc) if on_error else False
                    if not handled:
                        messagebox.showerror("خطأ", msg)
                else:
                    try:
                        done(result)
                    except Exception as e:  # noqa
                        self.set_status("خطأ في عرض النتيجة: " + str(e), "err")
                        messagebox.showerror("خطأ", str(e))
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def open_conn(self):
        if not self.creds:
            raise RuntimeError("لا يوجد اتصال بقاعدة البيانات. افتح «الإعدادات» واتصل أولاً.")
        user, pwd, dsn = self.creds
        return oracledb.connect(user=user, password=pwd, dsn=dsn)

    def require_connection(self):
        if not self.creds:
            messagebox.showwarning("تنبيه", "اتصل بقاعدة البيانات أولاً من صفحة «الإعدادات».")
            self.show_page("settings")
            return False
        return True

    # ==================================================================
    #  الصفحة: الإعدادات (الاتصال)
    # ==================================================================
    def _build_page_settings(self):
        body = self._page("settings", "الإعدادات",
                          "إعدادات الاتصال بقاعدة البيانات")
        c = card(body)
        c.pack(anchor="ne", fill="x")
        inner = tk.Frame(c, bg="white")
        inner.pack(fill="x", padx=26, pady=22)

        self.v_user = tk.StringVar(value=DB_USER)
        self.v_pass = tk.StringVar(value=DB_PASSWORD)
        self.v_dsn = tk.StringVar(value=DB_DSN)

        def field(label, var, show=None, hint="", example=""):
            tk.Label(inner, text=label, bg="white", font=FONT_BOLD, anchor="e").pack(fill="x")
            e = ttk.Entry(inner, textvariable=var, width=60, justify="right",
                          show=show if show else "")
            e.pack(fill="x", pady=(2, 0))
            if hint:
                tk.Label(inner, text=hint, bg="white", fg="#7A8896", font=FONT_SMALL,
                         anchor="e").pack(fill="x", pady=(2, 0))
            if example:
                tk.Label(inner, text=example, bg="white", fg="#7A8896",
                         font=("Consolas", 9), anchor="e").pack(fill="x")
            tk.Frame(inner, bg="white", height=12).pack()

        field("اسم المستخدم (المخطط)", self.v_user,
              hint="اسم المستخدم في قاعدة البيانات، مثل:", example="system")
        field("كلمة المرور", self.v_pass, show="*")
        field("عنوان الخادم", self.v_dsn,
              hint="الصيغة: المضيف ثم المنفذ ثم اسم الخدمة، مثل:",
              example="localhost:1521/orcl")

        btns = tk.Frame(inner, bg="white")
        btns.pack(fill="x", pady=(6, 0))
        self.btn_connect = ttk.Button(btns, text="اتصال", style="Accent.TButton",
                                      command=self.on_connect)
        self.btn_connect.pack(side="right", padx=4)
        self.btn_disconnect = ttk.Button(btns, text="قطع الاتصال",
                                         command=self.on_disconnect)
        self.btn_disconnect.pack(side="right", padx=4)
        self.set_conn = ConnIndicator(inner, "white", CLR_OK, CLR_ERR, FONT_BOLD)
        self.set_conn.pack(anchor="e", pady=(14, 0))

    def set_connected(self, ok, text=""):
        for ind in (self.sb_conn, self.bar_conn, self.set_conn):
            ind.set(ok, text)

    def on_connect(self):
        user, pwd, dsn = (self.v_user.get().strip(), self.v_pass.get(),
                          self.v_dsn.get().strip())
        if not user or not dsn:
            messagebox.showwarning("تنبيه", "أدخل اسم المستخدم وعنوان الخادم.")
            return
        self.btn_connect.state(["disabled"])

        def work():
            conn = oracledb.connect(user=user, password=pwd, dsn=dsn)
            try:
                cur = conn.cursor()
                cur.execute("SELECT USER, SYS_CONTEXT('USERENV','DB_NAME') FROM dual")
                return cur.fetchone()
            finally:
                conn.close()

        def done(res):
            self.btn_connect.state(["!disabled"])
            self.creds = (user, pwd, dsn)
            self.meta.clear()
            self.set_connected(True, f"{res[0]} @ {res[1]}")
            self.set_status("تم الاتصال بقاعدة البيانات بنجاح.", "ok")
            self.show_page("home")

        def on_error(_exc):
            self.btn_connect.state(["!disabled"])
            return False

        self.run_bg(work, done, "جارٍ الاتصال...", on_error)

    def on_disconnect(self):
        self.creds = None
        self.meta.clear()
        self.set_connected(False)
        self.set_status("تم قطع الاتصال.", "warn")

    # ==================================================================
    #  الصفحة: الرئيسية (لوحة المعلومات)
    # ==================================================================
    def _build_page_home(self):
        outer = self._page("home", "الرئيسية", "تقارير وإحصاءات جاهزة عن بيانات الجامعة")
        cv = tk.Canvas(outer, bg=CLR_BG, highlightthickness=0)
        vs = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=vs.set)
        vs.pack(side="left", fill="y")
        cv.pack(side="right", fill="both", expand=True)
        body = tk.Frame(cv, bg=CLR_BG)
        win = cv.create_window((0, 0), window=body, anchor="nw")
        body.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
        self.home_canvas = cv

        # --- بطاقات الأرقام ---
        row = tk.Frame(body, bg=CLR_BG)
        row.pack(fill="x", padx=2)
        self.stat_labels = {}
        stats = [("learners", "الطلاب"), ("profs", "أعضاء الهيئة"),
                 ("subjects", "المقررات"), ("regs", "التسجيلات"),
                 ("tests", "الامتحانات"), ("avg", "متوسط العلامات"),
                 ("pass", "نسبة النجاح")]
        for key, title in stats:
            c = card(row)
            c.pack(side="right", fill="both", expand=True, padx=4)
            tk.Frame(c, bg=CLR_ACCENT, height=4).pack(fill="x")
            lbl = tk.Label(c, text="-", font=("Tahoma", 22, "bold"), bg="white",
                           fg=CLR_HEADER)
            lbl.pack(pady=(12, 0))
            tk.Label(c, text=title, font=FONT_BOLD, bg="white",
                     fg="#6B7C8C").pack(pady=(0, 12))
            self.stat_labels[key] = lbl

        def panel(parent, col):
            c = card(parent)
            c.grid(row=0, column=col, sticky="nsew", padx=4)
            parent.columnconfigure(col, weight=1, uniform="g")
            return c

        # --- صف المخططات ---
        g1 = tk.Frame(body, bg=CLR_BG)
        g1.pack(fill="x", pady=(14, 0), padx=2)
        self.ch_dept = BarChart(panel(g1, 2), "عدد الطلاب في كل قسم", "#2A7F9E")
        self.ch_dept.pack(fill="both", expand=True)
        self.ch_grade = BarChart(panel(g1, 1), "توزيع التقديرات النهائية", "#3E9B6B")
        self.ch_grade.pack(fill="both", expand=True)
        self.ch_state = BarChart(panel(g1, 0), "حالات التسجيل في المقررات", "#C98A2B")
        self.ch_state.pack(fill="both", expand=True)

        # --- صف المخطط والجداول ---
        g2 = tk.Frame(body, bg=CLR_BG)
        g2.pack(fill="x", pady=(14, 0), padx=2)
        self.ch_term = BarChart(panel(g2, 2), "عدد التسجيلات في كل فصل", "#7A63B8")
        self.ch_term.pack(fill="both", expand=True)

        def table_panel(col, title, cols, heads, widths):
            c = panel(g2, col)
            tk.Label(c, text=title, font=FONT_BOLD, bg="white", fg=CLR_HEADER,
                     anchor="e").pack(fill="x", padx=14, pady=(10, 4))
            f, tree = make_tree(c, cols, heads, widths)
            tree.configure(height=6)
            f.pack(fill="both", expand=True, padx=6, pady=(0, 8))
            return tree, (cols, heads, widths)

        self.tree_top, self.meta_top = table_panel(
            1, "أعلى 5 علامات نهائية في 2025", ("n", "c", "m"),
            ("الطالب", "المقرر", "العلامة"), (110, 130, 60))
        self.tree_avg, self.meta_avg = table_panel(
            0, "متوسط العلامات حسب المقرر", ("c", "a", "k"),
            ("المقرر", "المتوسط", "الطلاب"), (140, 70, 60))

        foot = tk.Frame(body, bg=CLR_BG)
        foot.pack(fill="x", pady=12, padx=4)
        ttk.Button(foot, text="تحديث التقارير", style="Accent.TButton",
                   command=self.home_refresh).pack(side="right")
        self.lbl_home_time = tk.Label(foot, text="", bg=CLR_BG, fg="#6B7C8C",
                                      font=FONT_SMALL)
        self.lbl_home_time.pack(side="right", padx=12)

    def home_refresh(self):
        if not self.creds:
            return
        q_counts = (
            "SELECT (SELECT COUNT(*) FROM UA_LEARNER), (SELECT COUNT(*) FROM UA_PROFESSOR), "
            "(SELECT COUNT(*) FROM UA_SUBJECT), (SELECT COUNT(*) FROM UA_REGISTRATION), "
            "(SELECT COUNT(*) FROM UA_TEST), "
            "(SELECT ROUND(AVG(final_mark), 1) FROM UA_COURSE_RESULT), "
            "(SELECT ROUND(100 * SUM(CASE WHEN pass_flag = 'Y' THEN 1 ELSE 0 END) "
            "/ NULLIF(COUNT(*), 0), 1) FROM UA_COURSE_RESULT) FROM dual")
        q_dept = ("SELECT d.dept_title, COUNT(l.learner_no) FROM UA_DEPT d "
                  "LEFT JOIN UA_LEARNER l ON l.dept_ref = d.dept_no "
                  "GROUP BY d.dept_title ORDER BY 2 DESC, 1")
        q_grade = ("SELECT NVL(grade_letter, '-'), COUNT(*) FROM UA_COURSE_RESULT "
                   "GROUP BY grade_letter ORDER BY grade_letter")
        q_state = ("SELECT reg_state, COUNT(*) FROM UA_REGISTRATION "
                   "GROUP BY reg_state ORDER BY 2 DESC")
        q_term = ("SELECT t.term_title || ' ' || t.term_year, COUNT(g.reg_no) FROM UA_TERM t "
                  "LEFT JOIN UA_REGISTRATION g ON g.term_ref = t.term_no "
                  "GROUP BY t.term_no, t.term_title, t.term_year "
                  "ORDER BY t.term_year, t.term_no")
        q_top = ("SELECT p.first_name || ' ' || p.last_name, s.subj_title, r.final_mark "
                 "FROM UA_COURSE_RESULT r "
                 "JOIN UA_REGISTRATION g ON g.reg_no = r.reg_ref "
                 "JOIN UA_LEARNER l ON l.learner_no = g.learner_ref "
                 "JOIN UA_PERSON p ON p.person_no = l.learner_no "
                 "JOIN UA_SUBJECT s ON s.subj_no = g.subj_ref "
                 "JOIN UA_TERM t ON t.term_no = g.term_ref "
                 "WHERE t.term_year = 2025 "
                 "ORDER BY r.final_mark DESC, 1 FETCH FIRST 5 ROWS ONLY")
        q_avg = ("SELECT s.subj_title, ROUND(AVG(r.final_mark), 1), COUNT(*) "
                 "FROM UA_COURSE_RESULT r "
                 "JOIN UA_REGISTRATION g ON g.reg_no = r.reg_ref "
                 "JOIN UA_SUBJECT s ON s.subj_no = g.subj_ref "
                 "GROUP BY s.subj_title ORDER BY 2 DESC, 1 FETCH FIRST 6 ROWS ONLY")

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                out = {}
                cur.execute(q_counts)
                out["counts"] = cur.fetchone()
                for key, q in (("dept", q_dept), ("grade", q_grade), ("state", q_state),
                               ("term", q_term), ("top", q_top), ("avg", q_avg)):
                    cur.execute(q)
                    out[key] = cur.fetchall()
                return out
            finally:
                conn.close()

        def done(res):
            keys = ("learners", "profs", "subjects", "regs", "tests", "avg", "pass")
            for key, v in zip(keys, res["counts"]):
                if v is None:
                    txt = "-"
                elif key == "pass":
                    txt = f"{fmt_cell(v)}%"
                else:
                    txt = fmt_cell(v)
                self.stat_labels[key].config(text=txt)
            self.ch_dept.set_data(res["dept"][:7])
            self.ch_grade.set_data(res["grade"])
            self.ch_state.set_data([(choice_to_text("REG_STATE", a), b)
                                    for a, b in res["state"]])
            self.ch_term.set_data(res["term"][-7:])
            for tree, meta, key in ((self.tree_top, self.meta_top, "top"),
                                    (self.tree_avg, self.meta_avg, "avg")):
                cols, heads, widths = meta
                fill_tree(tree, cols, [[fmt_cell(v) for v in r] for r in res[key]],
                          heads, widths)
            self.lbl_home_time.config(
                text=f"آخر تحديث: {datetime.now():%Y-%m-%d %H:%M}")
            self.set_status("تم تحديث التقارير والإحصاءات.", "ok")

        def on_error(_exc):
            for lbl in self.stat_labels.values():
                lbl.config(text="-")
            for ch in (self.ch_dept, self.ch_grade, self.ch_state, self.ch_term):
                ch.set_data([])
            self.set_status("الجداول غير موجودة بعد: أنشئها من «الجداول والقيود».", "warn")
            return True

        self.run_bg(work, done, "جارٍ تحديث التقارير...", on_error)

    # ==================================================================
    #  الصفحة: الجداول والقيود
    # ==================================================================
    def _build_page_setup(self):
        body = self._page("setup", "الجداول والقيود",
                          "Python إنشاء جداول قاعدة البيانات والمفاتيح والقيود من ")
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="إنشاء كل الجداول والقيود", style="Accent.TButton",
                   command=self.ddl_create_all).pack(side="right", padx=4)
        ttk.Button(bar, text="إدخال البيانات التجريبية", style="Accent.TButton",
                   command=self.ddl_insert_sample).pack(side="right", padx=4)
        ttk.Button(bar, text="التحقق من عدد الجداول",
                   command=self.ddl_verify).pack(side="right", padx=4)
        ttk.Button(bar, text="حذف كل الجداول", style="Danger.TButton",
                   command=self.ddl_drop_all).pack(side="right", padx=4)

        pan = ttk.PanedWindow(body, orient="vertical")
        pan.pack(fill="both", expand=True)
        box1 = ttk.LabelFrame(pan, text="تعليمات الإنشاء التي سينفذها البرنامج",
                              style="Card.TLabelframe", padding=6)
        f1, self.txt_ddl = make_text(box1, height=12)
        f1.pack(fill="both", expand=True)
        self.txt_ddl.insert("1.0", ";\n\n".join(s.strip().rstrip(";") for _, s in DDL_STATEMENTS).strip() + ";")
        self.txt_ddl.config(state="disabled")
        pan.add(box1, weight=3)

        box2 = ttk.LabelFrame(pan, text="سجل التنفيذ", style="Card.TLabelframe", padding=6)
        f2, self.txt_ddl_log = make_text(box2, height=8)
        f2.pack(fill="both", expand=True)
        self.txt_ddl_log.tag_configure("ok", foreground=CLR_OK)
        self.txt_ddl_log.tag_configure("skip", foreground=CLR_WARN)
        self.txt_ddl_log.tag_configure("err", foreground=CLR_ERR)
        pan.add(box2, weight=2)

    def _log(self, txt_widget, lines):
        txt_widget.config(state="normal")
        for tag, line in lines:
            txt_widget.insert("end", line + "\n", tag)
        txt_widget.see("end")
        txt_widget.config(state="disabled")

    def _clear_log(self, txt_widget):
        txt_widget.config(state="normal")
        txt_widget.delete("1.0", "end")
        txt_widget.config(state="disabled")

    def ddl_create_all(self):
        if not self.require_connection():
            return
        self._clear_log(self.txt_ddl_log)

        def work():
            out = []
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                for label, sql in DDL_STATEMENTS:
                    try:
                        cur.execute(sql)
                        out.append(("ok", f"[OK]       {label}"))
                    except oracledb.DatabaseError as e:
                        if oracle_code(e) in ALREADY_EXISTS_CODES:
                            out.append(("skip", f"[EXISTS]   {label}"))
                        else:
                            out.append(("err", f"[ERROR]    {label}  ->  "
                                               f"{format_db_error(e).splitlines()[-1]}"))
            finally:
                conn.close()
            return out

        def done(out):
            self.meta.clear()
            self._log(self.txt_ddl_log, out)
            errs = sum(1 for k, _ in out if k == "err")
            if errs:
                self.set_status(f"انتهى الإنشاء مع {errs} أخطاء. راجع السجل.", "err")
                messagebox.showwarning("إنشاء الجداول", f"انتهى التنفيذ مع {errs} أخطاء.")
            else:
                self.set_status("تم إنشاء الجداول والقيود بنجاح.", "ok")
                messagebox.showinfo("إنشاء الجداول", "تم إنشاء الجداول والقيود بنجاح.")

        self.run_bg(work, done, "جارٍ إنشاء الجداول...")

    def ddl_insert_sample(self):
        """إدخال البيانات التجريبية (من SAMPLE_DATA) داخل معاملة واحدة."""
        if not self.require_connection():
            return
        total = sum(len(items) for _, items in SAMPLE_DATA)
        if not messagebox.askyesno(
                "إدخال البيانات التجريبية",
                f"سيتم تنفيذ {total} تعليمة (إدخال وتعديل) على الجداول.\n"
                "يجب أن تكون الجداول منشأة مسبقاً.\n\nهل تريد المتابعة؟"):
            return
        self._clear_log(self.txt_ddl_log)

        def work():
            out = []
            conn = self.open_conn()
            trigger_disabled = False
            failed = False
            try:
                cur = conn.cursor()
                # القادح يرفض الامتحانات ذات التواريخ القديمة، فنعطّله مؤقتاً
                try:
                    cur.execute(f"ALTER TRIGGER {TRIGGER_NAME} DISABLE")
                    trigger_disabled = True
                    out.append(("skip", f"[INFO]     تم تعطيل القادح {TRIGGER_NAME} مؤقتاً"))
                except oracledb.DatabaseError:
                    pass  # القادح غير موجود بعد
                for label, items in SAMPLE_DATA:
                    ok = dup = 0
                    err_msg = None
                    for stmt in items:
                        try:
                            cur.execute(stmt)
                            ok += 1
                        except oracledb.DatabaseError as e:
                            code = oracle_code(e)
                            if code == 1:            # ORA-00001: السجل موجود مسبقاً
                                dup += 1
                            else:
                                err_msg = format_db_error(e).splitlines()[-1]
                                if code == 942:
                                    err_msg = "الجدول غير موجود - أنشئ الجداول أولاً"
                                break
                    if err_msg:
                        failed = True
                        out.append(("err", f"[ERROR]    {label}  ->  {err_msg}"))
                        break
                    extra = f"  (موجود مسبقاً: {dup})" if dup else ""
                    out.append(("skip" if dup and not ok else "ok",
                                f"[OK]       {label}: {ok} تعليمة{extra}"))
                if failed:
                    conn.rollback()
                    out.append(("err", "تم التراجع عن كل التعديلات (لم يُحفظ شيء)."))
                else:
                    conn.commit()
            finally:
                if trigger_disabled:
                    try:
                        conn.cursor().execute(f"ALTER TRIGGER {TRIGGER_NAME} ENABLE")
                        out.append(("skip", f"[INFO]     تمت إعادة تفعيل القادح {TRIGGER_NAME}"))
                    except oracledb.DatabaseError as e:
                        out.append(("err", "تعذّرت إعادة تفعيل القادح: "
                                           + format_db_error(e).splitlines()[-1]))
                conn.close()
            return out, failed

        def done(res):
            out, failed = res
            self.meta.clear()
            self._log(self.txt_ddl_log, out)
            if failed:
                self.set_status("فشل إدخال البيانات التجريبية. راجع السجل.", "err")
                messagebox.showerror("البيانات التجريبية",
                                     "فشل الإدخال وتم التراجع. راجع سجل التنفيذ.")
            else:
                self.set_status("تم إدخال البيانات التجريبية بنجاح.", "ok")
                messagebox.showinfo("البيانات التجريبية", "تم إدخال البيانات التجريبية بنجاح.")

        self.run_bg(work, done, "جارٍ إدخال البيانات التجريبية...")

    def ddl_verify(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(r"SELECT table_name FROM user_tables "
                            r"WHERE table_name LIKE 'UA\_%' ESCAPE '\' ORDER BY table_name")
                return [r[0] for r in cur.fetchall()]
            finally:
                conn.close()

        def done(names):
            self._clear_log(self.txt_ddl_log)
            self._log(self.txt_ddl_log,
                      [("ok", f"عدد الجداول الموجودة: {len(names)} من 16")] +
                      [("ok", "  - " + n) for n in names])
            self.set_status(f"عدد الجداول: {len(names)} من 16",
                            "ok" if len(names) == 16 else "warn")

        self.run_bg(work, done, "جارٍ التحقق...")

    def ddl_drop_all(self):
        if not self.require_connection():
            return
        if not messagebox.askyesno(
                "تأكيد الحذف",
                "سيتم حذف جميع جداول النظام وبياناتها نهائياً.\nهل أنت متأكد؟"):
            return
        self._clear_log(self.txt_ddl_log)

        def work():
            out = []
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                try:
                    cur.execute(f"DROP VIEW {VIEW_NAME}")
                    out.append(("ok", f"[OK]       DROP VIEW {VIEW_NAME}"))
                except oracledb.DatabaseError:
                    pass
                for t in DROP_ORDER:
                    try:
                        cur.execute(f"DROP TABLE {t} CASCADE CONSTRAINTS")
                        out.append(("ok", f"[OK]       DROP TABLE {t}"))
                    except oracledb.DatabaseError as e:
                        if oracle_code(e) == 942:
                            out.append(("skip", f"[MISSING]  {t}"))
                        else:
                            out.append(("err", f"[ERROR]    {t} -> "
                                               f"{format_db_error(e).splitlines()[-1]}"))
            finally:
                conn.close()
            return out

        def done(out):
            self.meta.clear()
            self._log(self.txt_ddl_log, out)
            self.set_status("تم حذف الجداول.", "ok")

        self.run_bg(work, done, "جارٍ حذف الجداول...")

    # ==================================================================
    #  الصفحة: إدارة البيانات (CRUD كامل)
    # ==================================================================
    def _build_page_data(self):
        body = self._page("data", "إدارة البيانات",
                          "عرض السجلات وإضافتها وتعديلها وحذفها")
        tool = card(body)
        tool.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(tool, bg="white")
        inner.pack(fill="x", padx=14, pady=10)

        ttk.Button(inner, text="إضافة", style="Accent.TButton",
                   command=self.data_add).pack(side="right", padx=4)
        ttk.Button(inner, text="تعديل", command=self.data_edit).pack(side="right", padx=4)
        ttk.Button(inner, text="حذف", style="Danger.TButton",
                   command=self.data_delete).pack(side="right", padx=4)
        ttk.Button(inner, text="إدخال دفعة", command=self.data_batch).pack(side="right", padx=4)
        ttk.Button(inner, text="تحديث", command=self.data_refresh).pack(side="right", padx=4)

        self.v_search = tk.StringVar()
        self.v_search.trace_add("write", lambda *a: self._data_populate())
        ttk.Entry(inner, textvariable=self.v_search, width=24, justify="right").pack(
            side="left", padx=4)
        tk.Label(inner, text="بحث:", bg="white", font=FONT_BOLD).pack(side="left")

        tc = card(body)
        tc.pack(fill="both", expand=True)
        f, self.tree_data = make_tree(tc, ("c",))
        f.pack(fill="both", expand=True, padx=2, pady=2)
        self.tree_data.bind("<Double-1>", lambda e: self.data_edit())

        self.lbl_data_count = tk.Label(body, text="اختر الجدول من قائمة «إدارة البيانات» في الشريط الجانبي.", bg=CLR_BG,
                                       fg=CLR_ACCENT_DARK, font=FONT_BOLD, anchor="e")
        self.lbl_data_count.pack(fill="x", pady=(6, 0))

    def current_table(self):
        return self.current_tbl

    @staticmethod
    def _fetch_meta(cur, table):
        cur.execute("SELECT column_name, data_type, nullable FROM user_tab_columns "
                    "WHERE table_name = :t ORDER BY column_id", t=table)
        cols = cur.fetchall()
        cur.execute("SELECT cc.column_name FROM user_constraints c "
                    "JOIN user_cons_columns cc ON cc.constraint_name = c.constraint_name "
                    "WHERE c.constraint_type = 'P' AND c.table_name = :t "
                    "ORDER BY cc.position", t=table)
        pk = [r[0] for r in cur.fetchall()]
        return cols, pk

    def data_refresh(self):
        if not self.require_connection():
            return
        table = self.current_table()
        if not table:
            messagebox.showinfo("تنبيه", "اختر الجدول من قائمة «إدارة البيانات» في الشريط الجانبي.")
            return

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                meta = self._fetch_meta(cur, table)
                cur.execute(f"SELECT COUNT(*) FROM {table}")
                total = cur.fetchone()[0]
                cur.execute(f"SELECT * FROM {table} FETCH FIRST 1000 ROWS ONLY")
                cols = [d[0] for d in cur.description]
                return meta, total, cols, cur.fetchall()
            finally:
                conn.close()

        def done(res):
            if table != self.current_table():
                return
            meta, total, cols, rows = res
            self.meta[table] = meta
            self.data_cols = cols
            self.data_rows = rows
            self.data_total = total
            self._data_populate()
            self.set_status(f"تم عرض «{TABLE_LABELS[table]}».", "ok")

        self.run_bg(work, done, "جارٍ قراءة الجدول...")

    data_total = 0

    def _data_populate(self):
        if not self.data_cols:
            return
        needle = self.v_search.get().strip().lower()
        headings = [col_label(c) for c in self.data_cols]
        shown, display = {}, []
        for raw in self.data_rows:
            cells = [display_value(c, v) for c, v in zip(self.data_cols, raw)]
            if needle and not any(needle in x.lower() for x in cells):
                continue
            shown[str(len(display))] = raw
            display.append(cells)
        self.data_shown = shown
        fill_tree(self.tree_data, tuple(self.data_cols), display, headings)
        self.lbl_data_count.config(
            text=f"إجمالي السجلات: {self.data_total}   |   المعروض: {len(display)}")

    def _selected_raw(self):
        sel = self.tree_data.selection()
        if not sel:
            messagebox.showinfo("تنبيه", "حدد سجلاً من الجدول أولاً.")
            return None
        return self.data_shown.get(sel[0])

    def _ready_meta(self):
        table = self.current_table()
        meta = self.meta.get(table) if table else None
        if not meta:
            messagebox.showinfo("تنبيه", "اختر الجدول من قائمة «إدارة البيانات» في الشريط الجانبي أولاً.")
            return None, None
        return table, meta

    # ---------- إضافة ----------
    def data_add(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        RecordDialog(self, table, meta, None,
                     lambda vals, dlg: self._data_insert(table, vals, dlg))

    def _data_insert(self, table, vals, dlg):
        names = list(vals)
        params = [vals[n] for n in names]
        sql = (f"INSERT INTO {table} ({', '.join(names)}) "
               f"VALUES ({', '.join(':' + str(i + 1) for i in range(len(names)))})")

        def work():
            conn = self.open_conn()
            try:
                conn.cursor().execute(sql, params)
                conn.commit()
            finally:
                conn.close()
            return True

        def done(_):
            dlg.destroy()
            self.set_status("تمت إضافة السجل بنجاح.", "ok")
            self.data_refresh()

        self.run_bg(work, done, "جارٍ الحفظ...")

    # ---------- تعديل ----------
    def data_edit(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        raw = self._selected_raw()
        if raw is None:
            return
        cols, pk = meta
        if all(c[0] in pk for c in cols):
            messagebox.showinfo("تنبيه", "جميع حقول هذا الجدول مفاتيح، لا يمكن تعديلها. "
                                         "احذف السجل وأضف غيره.")
            return
        initial = dict(zip(self.data_cols, raw))
        old_pk = [initial[p] for p in pk]
        RecordDialog(self, table, meta, initial,
                     lambda vals, dlg: self._data_update(table, pk, old_pk, vals, dlg))

    def _data_update(self, table, pk, old_pk, vals, dlg):
        set_cols = [c for c in vals if c not in pk]
        params = [vals[c] for c in set_cols] + list(old_pk)
        sets = ", ".join(f"{c} = :{i + 1}" for i, c in enumerate(set_cols))
        where = " AND ".join(f"{p} = :{len(set_cols) + i + 1}" for i, p in enumerate(pk))
        sql = f"UPDATE {table} SET {sets} WHERE {where}"

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(sql, params)
                n = cur.rowcount
                conn.commit()
                return n
            finally:
                conn.close()

        def done(n):
            dlg.destroy()
            self.set_status(f"تم تعديل السجل ({n}).", "ok")
            self.data_refresh()

        self.run_bg(work, done, "جارٍ حفظ التعديل...")

    # ---------- حذف ----------
    def data_delete(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        raw = self._selected_raw()
        if raw is None:
            return
        cols, pk = meta
        if not pk:
            messagebox.showinfo("تنبيه", "لا يوجد مفتاح أساسي لتحديد السجل.")
            return
        row = dict(zip(self.data_cols, raw))
        old_pk = [row[p] for p in pk]
        summary = "  |  ".join(f"{col_label(p)}: {fmt_cell(row[p])}" for p in pk)
        if not messagebox.askyesno("تأكيد الحذف",
                                   f"هل تريد حذف هذا السجل نهائياً؟\n\n{summary}"):
            return
        where = " AND ".join(f"{p} = :{i + 1}" for i, p in enumerate(pk))
        sql = f"DELETE FROM {table} WHERE {where}"

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(sql, old_pk)
                n = cur.rowcount
                conn.commit()
                return n
            finally:
                conn.close()

        def done(n):
            self.set_status(f"تم حذف السجل ({n}).", "ok")
            self.data_refresh()

        self.run_bg(work, done, "جارٍ الحذف...")

    # ---------- إدخال دفعة ----------
    def data_batch(self):
        if not self.require_connection():
            return
        table, meta = self._ready_meta()
        if not table:
            return
        skip = DEFAULTED_COLUMNS.get(table, [])
        bcols = [c for c in meta[0] if c[0] not in skip]

        dlg = tk.Toplevel(self)
        dlg.title(f"إدخال دفعة - {TABLE_LABELS[table]}")
        dlg.configure(bg=CLR_BG)
        dlg.transient(self)
        tk.Label(dlg, text=f"إدخال دفعة سجلات في «{TABLE_LABELS[table]}»",
                 font=FONT_BOLD, bg=CLR_HEADER, fg="white", anchor="e",
                 padx=16, pady=10).pack(fill="x")
        tk.Label(dlg, text="اكتب سجلاً في كل سطر، والقيم مفصولة بفاصلة وبهذا الترتيب:",
                 bg=CLR_BG, anchor="e").pack(fill="x", padx=16, pady=(12, 2))
        tk.Label(dlg, text="  ،  ".join(col_label(c[0]) for c in bcols), bg=CLR_BG,
                 fg=CLR_ACCENT_DARK, font=FONT_BOLD, wraplength=640, justify="right",
                 anchor="e").pack(fill="x", padx=16)
        f, txt = make_text(dlg, height=9)
        f.pack(fill="both", expand=True, padx=16, pady=10)
        tk.Label(dlg, text="التواريخ بصيغة 2025-09-01 ، والحقل الفارغ يُترك بين فاصلتين.",
                 bg=CLR_BG, fg="#7A8896", font=FONT_SMALL, anchor="e").pack(fill="x", padx=16)

        def submit():
            text = txt.get("1.0", "end").strip()
            if not text:
                messagebox.showwarning("تنبيه", "اكتب سجلاً واحداً على الأقل.", parent=dlg)
                return
            rows = []
            try:
                for n, rec in enumerate(csv.reader(text.splitlines(),
                                                   skipinitialspace=True), 1):
                    if not rec:
                        continue
                    if len(rec) != len(bcols):
                        raise ValueError(f"السطر {n}: عدد القيم {len(rec)} "
                                         f"والمطلوب {len(bcols)}.")
                    row = []
                    for (name, dtype, nullable), raw in zip(bcols, rec):
                        if raw.strip() == "" and nullable == "N":
                            raise ValueError(f"السطر {n}: الحقل «{col_label(name)}» إلزامي.")
                        row.append(convert_value(raw, dtype))
                    rows.append(tuple(row))
            except ValueError as e:
                messagebox.showerror("بيانات غير صحيحة", str(e), parent=dlg)
                return
            sql = (f"INSERT INTO {table} ({', '.join(c[0] for c in bcols)}) "
                   f"VALUES ({', '.join(':' + str(i + 1) for i in range(len(bcols)))})")

            def work():
                conn = self.open_conn()
                try:
                    cur = conn.cursor()
                    cur.executemany(sql, rows)
                    conn.commit()
                finally:
                    conn.close()
                return len(rows)

            def done(n):
                dlg.destroy()
                self.set_status(f"تم إدخال {n} سجل دفعة واحدة.", "ok")
                self.data_refresh()

            self.run_bg(work, done, "جارٍ إدخال الدفعة...")

        btns = tk.Frame(dlg, bg=CLR_BG)
        btns.pack(fill="x", padx=16, pady=(8, 14))
        ttk.Button(btns, text="إدخال الدفعة", style="Accent.TButton",
                   command=submit).pack(side="right", padx=4)
        ttk.Button(btns, text="إلغاء", command=dlg.destroy).pack(side="right", padx=4)
        dlg.wait_visibility()
        dlg.grab_set()

    # ==================================================================
    #  الصفحة: المنظار
    # ==================================================================
    def _build_page_view(self):
        body = self._page("view", "نتائج 2025 (المنظار)",
                          "الطلاب وعلاماتهم النهائية خلال عام 2025 مرتبة تنازلياً")
        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="عرض نتائج المنظار", style="Accent.TButton",
                   command=self.view_show).pack(side="right", padx=4)
        ttk.Button(bar, text="إنشاء / تحديث المنظار",
                   command=self.view_create).pack(side="right", padx=4)
        self.lbl_view_count = tk.Label(bar, text="", bg=CLR_BG, fg=CLR_ACCENT_DARK,
                                       font=FONT_BOLD)
        self.lbl_view_count.pack(side="left", padx=6)

        pan = ttk.PanedWindow(body, orient="vertical")
        pan.pack(fill="both", expand=True)
        box1 = ttk.LabelFrame(pan, text="تعريف المنظار", style="Card.TLabelframe", padding=6)
        f1, txt = make_text(box1, height=9)
        f1.pack(fill="both", expand=True)
        txt.insert("1.0", VIEW_SQL + ";")
        txt.config(state="disabled")
        pan.add(box1, weight=2)

        box2 = ttk.LabelFrame(pan, text="نتائج المنظار", style="Card.TLabelframe", padding=6)
        cols = ("rank", "student_name", "course_name", "final_mark", "grade_letter")
        heads = ("#", "اسم الطالب", "اسم المقرر", "العلامة النهائية", "التقدير")
        f2, self.tree_view = make_tree(box2, cols, heads, (50, 260, 260, 140, 100))
        f2.pack(fill="both", expand=True)
        pan.add(box2, weight=4)

    def view_create(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                conn.cursor().execute(VIEW_SQL)
            finally:
                conn.close()
            return True

        def done(_):
            self.set_status("تم إنشاء المنظار بنجاح.", "ok")
            messagebox.showinfo("المنظار", "تم إنشاء المنظار بنجاح.")

        self.run_bg(work, done, "جارٍ إنشاء المنظار...")

    def view_show(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute(VIEW_SELECT)
                return cur.fetchall()
            finally:
                conn.close()

        def done(rows):
            cols = ("rank", "student_name", "course_name", "final_mark", "grade_letter")
            heads = ("#", "اسم الطالب", "اسم المقرر", "العلامة النهائية", "التقدير")
            numbered = [[i + 1] + [fmt_cell(v) for v in r] for i, r in enumerate(rows)]
            fill_tree(self.tree_view, cols, numbered, heads, (50, 260, 260, 140, 100))
            self.lbl_view_count.config(text=f"عدد الصفوف: {len(rows)}")
            self.set_status("تم عرض نتائج المنظار.", "ok")
            if not rows:
                messagebox.showinfo("المنظار", "لا توجد نتائج. هل أدخلت البيانات "
                                                "وأنشأت المنظار؟")

        self.run_bg(work, done, "جارٍ قراءة المنظار...")

    # ==================================================================
    #  الصفحة: اختبار القادح
    # ==================================================================
    def _build_page_trigger(self):
        body = self._page("trigger", "اختبار القادح",
                          "منع تسجيل امتحان تاريخه أقدم من تاريخ اليوم")
        top = card(body)
        top.pack(fill="x", pady=(0, 10))
        inner = tk.Frame(top, bg="white")
        inner.pack(fill="x", padx=16, pady=12)
        self.v_ok_date = tk.StringVar(
            value=(date.today() + timedelta(days=30)).strftime("%Y-%m-%d"))
        self.v_bad_date = tk.StringVar(
            value=(date.today() - timedelta(days=30)).strftime("%Y-%m-%d"))
        tk.Label(inner, text="تاريخ الامتحان الصحيح (مستقبلي):", bg="white",
                 font=FONT_BOLD).pack(side="right")
        ttk.Entry(inner, textvariable=self.v_ok_date, width=13, justify="center").pack(
            side="right", padx=8)
        tk.Label(inner, text="تاريخ الامتحان الخاطئ (قديم):", bg="white",
                 font=FONT_BOLD).pack(side="right", padx=(24, 0))
        ttk.Entry(inner, textvariable=self.v_bad_date, width=13, justify="center").pack(
            side="right", padx=8)

        bar = ttk.Frame(body)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(bar, text="إنشاء / تحديث القادح", style="Accent.TButton",
                   command=self.trg_create).pack(side="right", padx=4)
        ttk.Button(bar, text="اختبار إدخال صحيح", command=self.trg_test_valid).pack(
            side="right", padx=4)
        ttk.Button(bar, text="اختبار إدخال خاطئ", command=self.trg_test_invalid).pack(
            side="right", padx=4)
        ttk.Button(bar, text="حذف الامتحان التجريبي", command=self.trg_cleanup).pack(
            side="right", padx=4)

        pan = ttk.PanedWindow(body, orient="vertical")
        pan.pack(fill="both", expand=True)
        box1 = ttk.LabelFrame(pan, text="تعريف القادح", style="Card.TLabelframe", padding=6)
        f1, txt = make_text(box1, height=9)
        f1.pack(fill="both", expand=True)
        txt.insert("1.0", TRIGGER_SQL)
        txt.config(state="disabled")
        pan.add(box1, weight=2)

        box2 = ttk.LabelFrame(pan, text="سجل الاختبار", style="Card.TLabelframe", padding=6)
        f2, self.txt_trg = make_text(box2, height=8, mono=False, wrap="word")
        f2.pack(fill="both", expand=True)
        self.txt_trg.tag_configure("ok", foreground=CLR_OK)
        self.txt_trg.tag_configure("err", foreground=CLR_ERR)
        self.txt_trg.tag_configure("info", foreground=CLR_TEXT)
        pan.add(box2, weight=3)

    def trg_create(self):
        if not self.require_connection():
            return

        def work():
            conn = self.open_conn()
            try:
                conn.cursor().execute(TRIGGER_SQL)
            finally:
                conn.close()
            return True

        def done(_):
            self._log(self.txt_trg, [("ok", "تم إنشاء القادح بنجاح.")])
            self.set_status("تم إنشاء القادح.", "ok")
            messagebox.showinfo("القادح", "تم إنشاء القادح بنجاح.")

        self.run_bg(work, done, "جارٍ إنشاء القادح...")

    def _trg_insert(self, date_text, commit):
        """يحاول إدخال امتحان بالتاريخ المعطى. يعيد (accepted, test_no, message)."""
        when = convert_value(date_text, "DATE")
        conn = self.open_conn()
        try:
            cur = conn.cursor()
            cur.execute("SELECT NVL(MAX(test_no), 0) + 1 FROM UA_TEST")
            test_no = cur.fetchone()[0]
            cur.execute("SELECT MIN(kind_no) FROM UA_TEST_KIND")
            kind = cur.fetchone()[0]
            cur.execute("SELECT subj_ref, term_ref FROM UA_TEST WHERE ROWNUM = 1")
            row = cur.fetchone()
            if kind is None or row is None:
                raise RuntimeError("لا توجد بيانات كافية في جدولي الامتحانات وأنواع الامتحانات. "
                                   "أدخل البيانات أولاً.")
            subj, term = row
            try:
                cur.execute(
                    "INSERT INTO UA_TEST (test_no, kind_ref, subj_ref, term_ref, "
                    "test_dt, max_mark, duration_min) "
                    "VALUES (:1, :2, :3, :4, :5, 100, 90)",
                    (test_no, kind, subj, term, when))
            except oracledb.DatabaseError as e:
                return False, test_no, format_db_error(e)
            if commit:
                conn.commit()
            else:
                conn.rollback()
            return True, test_no, "تم قبول الإدخال."
        finally:
            conn.close()

    def trg_test_valid(self):
        if not self.require_connection():
            return
        d = self.v_ok_date.get()

        def work():
            return self._trg_insert(d, commit=True)

        def done(res):
            ok, no, msg = res
            if ok:
                self.last_test_no = no
                self._log(self.txt_trg, [("ok", f"إدخال صحيح (التاريخ {d}): تم قبول الامتحان "
                                                f"رقم {no} وحُفظ في جدول الامتحانات.")])
                self.set_status("الإدخال الصحيح نجح.", "ok")
                messagebox.showinfo("إدخال صحيح", f"تم قبول الامتحان رقم {no} بتاريخ {d}.")
            else:
                self._log(self.txt_trg, [("err", f"إدخال صحيح: رُفض بشكل غير متوقع:\n{msg}")])
                messagebox.showerror("خطأ", msg)

        self.run_bg(work, done, "جارٍ اختبار الإدخال الصحيح...")

    def trg_test_invalid(self):
        if not self.require_connection():
            return
        d = self.v_bad_date.get()

        def work():
            return self._trg_insert(d, commit=False)   # لا يُحفظ أبداً

        def done(res):
            ok, no, msg = res
            if ok:
                self._log(self.txt_trg, [("err", f"إدخال خاطئ (التاريخ {d}): قُبل! "
                                                 f"القادح غير موجود. (تم التراجع)")])
                self.set_status("القادح لم يمنع الإدخال - أنشئه أولاً.", "err")
                messagebox.showwarning("تنبيه", "لم يُرفض الإدخال! أنشئ القادح أولاً.")
            else:
                self._log(self.txt_trg, [("ok", f"إدخال خاطئ (التاريخ {d}): رفض القادح "
                                                f"الإدخال:"), ("err", "    " + msg)])
                self.set_status("القادح منع الإدخال الخاطئ.", "ok")
                messagebox.showerror("رفض القادح",
                                     "تم منع تسجيل الامتحان لأن تاريخه قديم.\n\n" + msg)

        self.run_bg(work, done, "جارٍ اختبار الإدخال الخاطئ...")

    def trg_cleanup(self):
        if not self.require_connection():
            return
        if self.last_test_no is None:
            messagebox.showinfo("تنبيه", "لا يوجد امتحان تجريبي لحذفه.")
            return
        no = self.last_test_no

        def work():
            conn = self.open_conn()
            try:
                cur = conn.cursor()
                cur.execute("DELETE FROM UA_TEST WHERE test_no = :1", (no,))
                conn.commit()
                return cur.rowcount
            finally:
                conn.close()

        def done(n):
            self.last_test_no = None
            self._log(self.txt_trg, [("info", f"تم حذف الامتحان التجريبي رقم {no} ({n} سجل).")])
            self.set_status("تم حذف الامتحان التجريبي.", "ok")

        self.run_bg(work, done, "جارٍ الحذف...")


# ==========================================================================
#  نقطة التشغيل
# ==========================================================================
def main():
    app = EduProApp()
    app.mainloop()


if __name__ == "__main__":
    main()