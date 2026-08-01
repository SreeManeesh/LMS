import json
import os

import frappe

from lms.lms.doctype.lms_course.lms_course import update_course_statistics
from lms.lms.utils import create_discussion_topic, create_user, get_course_progress

DEMO_PASSWORD = "demo@123"

DEMO_USERS = [
	{
		"email": "demo.instructor@example.com",
		"first_name": "Arjun",
		"last_name": "Mehta",
		"full_name": "Arjun Mehta",
		"user_image": "/assets/lms/images/instructor.png",
		"roles": ["Moderator", "Course Creator"],
	},
	{
		"email": "demo.evaluator@example.com",
		"first_name": "Sneha",
		"last_name": "Rao",
		"full_name": "Sneha Rao",
		"user_image": "/assets/lms/images/student1.jpeg",
		"roles": ["Batch Evaluator"],
	},
	{
		"email": "demo.alice@example.com",
		"first_name": "Manisha",
		"last_name": "Sharma",
		"full_name": "Manisha Sharma",
		"user_image": "/assets/lms/images/student.jpg",
		"roles": [],
	},
	{
		"email": "demo.bob@example.com",
		"first_name": "Ram",
		"last_name": "Kumar",
		"full_name": "Ram Kumar",
		"user_image": "/assets/lms/images/student1.jpeg",
		"roles": [],
	},
	{
		"email": "demo.carol@example.com",
		"first_name": "Maneesha",
		"last_name": "Nair",
		"full_name": "Maneesha Nair",
		"user_image": "/assets/lms/images/student2.jpeg",
		"roles": [],
	},
]

def _course_spec(code, name, category, tags, video_link, short_introduction, blurb, quiz=None, assignment=None):
	spec = {
		"title": f"Proteccio Certified {name} ({code})",
		"category": category,
		"tags": tags,
		"video_link": video_link,
		"short_introduction": short_introduction,
		"chapters": [
			{
				"title": "Getting Started",
				"lessons": [
					{"title": "Welcome to the Course", "blocks": [{"type": "paragraph", "data": {"text": blurb}}]},
					{"title": "What You Will Learn", "blocks": [{"type": "list", "data": {"style": "ordered", "items": [{"content": "Understand the core concepts and terminology", "items": []}, {"content": "Work through real-world scenarios and checklists", "items": []}, {"content": "Complete the assessment to earn your certificate", "items": []}]}}]},
				],
			},
		],
	}
	if quiz or assignment:
		assessments = {"title": "Assessments", "lessons": []}
		if quiz:
			assessments["lessons"].append({"title": quiz, "blocks": [{"type": "quiz", "data": {"quiz": quiz}}]})
		if assignment:
			assessments["lessons"].append({"title": assignment, "blocks": [{"type": "assignment", "data": {"assignment": assignment}}]})
		spec["chapters"].append(assessments)
	return spec


DEMO_COURSES = [
	_course_spec(
		"PD-MC01", "Website Compliance Specialist", "Web Compliance", "Website, Compliance, DPDPA", "SLNSSz41v_o",
		"Learn to audit websites against DPDPA and global cookie rules.",
		"This micro course walks through a complete website compliance audit: consent banners, cookie classification, data collection mapping and corrective action plans.",
		quiz="Website Compliance Essentials Quiz", assignment="Website Compliance Audit Report",
	),
	_course_spec(
		"PD-MC02", "Cookie Compliance Specialist", "Web Compliance", "Cookies, Consent, GDPR", "VIt_bsbBjLI",
		"Understand cookie banners, consent and tracking under GDPR.",
		"Cookies are everywhere. This course explains first-party and third-party cookies, the GDPR consent requirement and how to build a compliant cookie banner.",
	),
	_course_spec(
		"PD-MC03", "Privacy Notice Specialist", "Data Privacy", "Privacy Notice, DPDPA", "gFXVCWmVQvQ",
		"Draft clear, lawful privacy notices for any organisation.",
		"A privacy notice is a promise in writing. Learn what DPDPA and GDPR require, how to structure a notice and how to keep it readable and accurate.",
		quiz="Privacy Notice Essentials Quiz", assignment="Draft a Privacy Notice",
	),
	_course_spec(
		"PD-MC04", "Data Retention Specialist", "Data Governance", "Retention, DPDPA", "SLNSSz41v_o",
		"Design retention schedules that balance law and business.",
		"Data that is kept too long is a liability. Learn how to build retention schedules, automate deletion and defend your schedule during an audit.",
	),
	_course_spec(
		"PD-MC05", "Privacy Risk Assessment Specialist", "Risk & Compliance", "Risk, DPDPA", "VIt_bsbBjLI",
		"Run privacy risk assessments with a repeatable method.",
		"Privacy risk assessments turn vague worries into scored findings. This course covers risk registers, likelihood and impact scoring and mitigation plans.",
	),
	_course_spec(
		"PD-MC06", "GDPR & DPDPA Essentials", "Data Privacy", "GDPR, DPDPA", "gFXVCWmVQvQ",
		"Compare and apply the GDPR and India's DPDPA.",
		"The GDPR and the DPDPA share DNA but differ in detail. Understand consent, rights, breach notification and penalties under both regimes.",
	),
	_course_spec(
		"PD-PC01", "Governance, Risk & Compliance Professional", "Risk & Compliance", "GRC, Governance", "SLNSSz41v_o",
		"Build a governance, risk and compliance programme.",
		"Governance sets direction, risk decides appetite and compliance keeps promises. Learn how the three work together inside a privacy programme.",
	),
	_course_spec(
		"PD-PC02", "Privacy Operations Professional", "Data Privacy", "Operations, Privacy", "VIt_bsbBjLI",
		"Run day-to-day privacy operations at scale.",
		"Privacy operations cover intake, requests, incidents and training. Learn how to run them with SLAs, workflows and clear ownership.",
	),
	_course_spec(
		"PD-PC03", "Information Governance Professional", "Data Governance", "Information, Governance", "gFXVCWmVQvQ",
		"Classify, control and govern information assets.",
		"Information governance decides what data exists, who may use it and when it must go. Covers classification frameworks, metadata and access control.",
	),
	_course_spec(
		"PD-PC04", "Privacy Compliance Manager", "Compliance Management", "Compliance, Management", "SLNSSz41v_o",
		"Manage compliance programmes end to end.",
		"Compliance managers map obligations to controls, evidence and reviews. Learn to build a compliance calendar and run annual assessments.",
	),
	_course_spec(
		"PD-PC05", "Data Privacy Professional", "Data Privacy", "Privacy, Professional", "VIt_bsbBjLI",
		"Become a well-rounded data privacy professional.",
		"The core body of privacy knowledge: principles, rights, lawful bases, impact assessments, breach response and the role of the DPO.",
	),
	_course_spec(
		"PD-PC06", "Privacy Auditor", "Risk & Compliance", "Audit, Compliance", "gFXVCWmVQvQ",
		"Plan and conduct effective privacy audits.",
		"Audits prove what the programme claims. Learn audit scoping, evidence collection, interviewing, finding reports and follow-up tracking.",
	),
	_course_spec(
		"PD-AC01", "Data Protection Officer", "Data Privacy", "DPO, DPDPA", "SLNSSz41v_o",
		"Step into the statutory DPO role with confidence.",
		"The DPO is the conscience of the organisation. This advanced course covers statutory duties, accountability, supervisory authority interaction and board reporting.",
		quiz="DPO Readiness Quiz", assignment="DPO Implementation Roadmap",
	),
	_course_spec(
		"PD-AC02", "Enterprise Privacy Risk Manager", "Risk & Compliance", "Risk, Enterprise", "VIt_bsbBjLI",
		"Manage privacy risk across a whole enterprise.",
		"Enterprise risk management applied to privacy: risk appetite statements, KRIs, third-party risk, M&A due diligence and audit committee reporting.",
	),
	_course_spec(
		"PD-AC03", "Consent Manager", "Compliance Management", "Consent, Management", "gFXVCWmVQvQ",
		"Design and run a consent management programme.",
		"Consent is the strongest lawful basis and the easiest to get wrong. Learn consent lifecycle, records of consent, withdrawal and preference centres.",
	),
]

DEMO_QUIZZES = [
	{
		"title": "Website Compliance Essentials Quiz",
		"passing_percentage": 60,
		"scheduled_date": "2026-08-03",
		"scheduled_time": "10:00:00",
		"questions": [
			{"question": "Which Indian law governs personal data protection?", "type": "Choices", "option_1": "DPDPA", "is_correct_1": 1, "option_2": "IT Act", "is_correct_2": 0, "option_3": "SEBI Act", "is_correct_3": 0, "marks": 5},
			{"question": "A consent banner is required before setting tracking cookies.", "type": "Choices", "option_1": "True", "is_correct_1": 1, "option_2": "False", "is_correct_2": 0, "marks": 5},
			{"question": "Which of these is a first-party cookie?", "type": "Choices", "option_1": "One set by the site you are visiting", "is_correct_1": 1, "option_2": "One set by a third-party advertiser", "is_correct_2": 0, "option_3": "One stored on a server", "is_correct_3": 0, "marks": 5},
			{"question": "What should a website audit map first?", "type": "Choices", "option_1": "Data collection points", "is_correct_1": 1, "option_2": "Colour palette", "is_correct_2": 0, "option_3": "Server uptime", "is_correct_3": 0, "marks": 5},
			{"question": "Name one document a compliance audit typically produces.", "type": "User Input", "possibility_1": "corrective action plan", "marks": 5},
		],
	},
	{
		"title": "Privacy Notice Essentials Quiz",
		"passing_percentage": 60,
		"scheduled_date": "2026-08-06",
		"scheduled_time": "11:00:00",
		"questions": [
			{"question": "A privacy notice should be written in plain language.", "type": "Choices", "option_1": "True", "is_correct_1": 1, "option_2": "False", "is_correct_2": 0, "marks": 5},
			{"question": "Which of these must a privacy notice disclose?", "type": "Choices", "option_1": "Purpose of data collection", "is_correct_1": 1, "option_2": "Employee salaries", "is_correct_2": 0, "option_3": "Server passwords", "is_correct_3": 0, "marks": 5},
			{"question": "When should the notice be shown to users?", "type": "Choices", "option_1": "Before data is collected", "is_correct_1": 1, "option_2": "After data is sold", "is_correct_2": 0, "option_3": "Only if asked", "is_correct_3": 0, "marks": 5},
			{"question": "Which of these is a data subject right under DPDPA?", "type": "Choices", "option_1": "Right to correction", "is_correct_1": 1, "option_2": "Right to free coffee", "is_correct_2": 0, "option_3": "Right to vote", "is_correct_3": 0, "marks": 5},
		],
	},
	{
		"title": "DPO Readiness Quiz",
		"passing_percentage": 70,
		"scheduled_date": "2026-08-10",
		"scheduled_time": "16:00:00",
		"questions": [
			{"question": "The DPO reports to which level?", "type": "Choices", "option_1": "Highest management level", "is_correct_1": 1, "option_2": "The marketing team", "is_correct_2": 0, "option_3": "The IT helpdesk", "is_correct_3": 0, "marks": 5},
			{"question": "A DPO may also be the head of marketing if there is no conflict of interest.", "type": "Choices", "option_1": "True", "is_correct_1": 1, "option_2": "False", "is_correct_2": 0, "marks": 5},
			{"question": "What does the DPO oversee?", "type": "Choices", "option_1": "The privacy programme end to end", "is_correct_1": 1, "option_2": "Only email servers", "is_correct_2": 0, "option_3": "Office furniture", "is_correct_3": 0, "marks": 5},
			{"question": "Who does the DPO engage with on enforcement?", "type": "Choices", "option_1": "The data protection authority", "is_correct_1": 1, "option_2": "Competitors", "is_correct_2": 0, "option_3": "Social media influencers", "is_correct_3": 0, "marks": 5},
		],
	},
]

DEMO_ASSIGNMENTS = [
	{
		"title": "Website Compliance Audit Report",
		"question": "Pick any public website and audit it for data protection compliance: list the data collected, cookie usage, consent mechanisms and three corrective actions. Format the report with a findings table.",
		"type": "Text",
		"course_title": "Proteccio Certified Website Compliance Specialist (PD-MC01)",
		"scheduled_date": "2026-08-05",
		"scheduled_time": "09:30:00",
		"show_answer": 0,
		"answer": "",
	},
	{
		"title": "Draft a Privacy Notice",
		"question": "Draft a privacy notice for a small e-commerce store: what data is collected, why, how long it is kept and how users can exercise their rights. Submit a link to your hosted draft.",
		"type": "URL",
		"course_title": "Proteccio Certified Privacy Notice Specialist (PD-MC03)",
		"scheduled_date": "2026-08-08",
		"scheduled_time": "12:00:00",
		"show_answer": 0,
		"answer": "",
	},
	{
		"title": "DPO Implementation Roadmap",
		"question": "Outline a 90-day plan to set up a DPO function for a mid-sized company: staffing, training, policy rollout, first risk assessment and a board update. Paste your plan with milestone dates.",
		"type": "Text",
		"course_title": "Proteccio Certified Data Protection Officer (PD-AC01)",
		"scheduled_date": "2026-08-12",
		"scheduled_time": "17:30:00",
		"show_answer": 0,
		"answer": "",
	},
]

DEMO_PROGRAMS = [
	{
		"title": "Website & Privacy Compliance Path",
		"published": 1,
		"enforce_course_order": 1,
		"courses": ["Proteccio Certified Website Compliance Specialist (PD-MC01)", "Proteccio Certified Cookie Compliance Specialist (PD-MC02)", "Proteccio Certified Privacy Notice Specialist (PD-MC03)"],
		"members": ["demo.alice@example.com", "demo.bob@example.com"],
	},
	{
		"title": "Data Protection Officer Track",
		"published": 1,
		"enforce_course_order": 0,
		"courses": ["Proteccio Certified Privacy Risk Assessment Specialist (PD-MC05)", "Proteccio Certified Governance, Risk & Compliance Professional (PD-PC01)", "Proteccio Certified Data Protection Officer (PD-AC01)"],
		"members": ["demo.carol@example.com"],
	},
]

DEMO_BATCHES = [
	{
		"title": "Website Compliance — July Cohort",
		"description": "Live weekday sessions for the Website Compliance Specialist course.",
		"batch_details": "Classes run Monday to Friday. Recordings stay available for a week after each session.",
		"category": "Web Compliance",
		"published": 1,
		"seat_count": 30,
		"medium": "Online",
		"allow_self_enrollment": 1,
		"timezone": "Asia/Kolkata",
		"start_day_offset": 7,
		"end_day_offset": 45,
		"start_time": "10:00:00",
		"end_time": "12:00:00",
		"courses": [{"course_title": "Proteccio Certified Website Compliance Specialist (PD-MC01)", "evaluator": "demo.evaluator@example.com"}],
		"students": ["demo.alice@example.com", "demo.bob@example.com"],
	},
	{
		"title": "DPO Preparation — Weekend Batch",
		"description": "Weekend classes for the Data Protection Officer course.",
		"batch_details": "Saturdays and Sundays from 3 PM to 5 PM.",
		"category": "Data Privacy",
		"published": 1,
		"seat_count": 20,
		"medium": "Online",
		"allow_self_enrollment": 1,
		"timezone": "Asia/Kolkata",
		"start_day_offset": 10,
		"end_day_offset": 60,
		"start_time": "15:00:00",
		"end_time": "17:00:00",
		"courses": [{"course_title": "Proteccio Certified Data Protection Officer (PD-AC01)", "evaluator": "demo.evaluator@example.com"}],
		"students": ["demo.carol@example.com"],
	},
]

DEMO_JOBS = [
	{
		"job_title": "Frontend Developer",
		"company_name": "Acme Corp",
		"location": "Mumbai",
		"country": "India",
		"type": "Full Time",
		"status": "Open",
		"description": "We are looking for a frontend developer who loves clean HTML, CSS and JavaScript. You will build interfaces for our learning platform.",
		"company_website": "https://www.acme.example.com",
		"company_email_address": "hr@acme.example.com",
		"company_logo": "/assets/lms/images/course_card.jpeg",
	},
	{
		"job_title": "Data Analyst",
		"company_name": "TechNova",
		"location": "Bengaluru",
		"country": "India",
		"type": "Full Time",
		"status": "Open",
		"description": "Join our analytics team to turn raw data into dashboards and decisions using Python and SQL.",
		"company_website": "https://www.technova.example.com",
		"company_email_address": "careers@technova.example.com",
		"company_logo": "/assets/lms/images/course_card.jpeg",
	},
	{
		"job_title": "UI/UX Designer",
		"company_name": "PixelWorks",
		"location": "Hyderabad",
		"country": "India",
		"type": "Part Time",
		"status": "Closed",
		"description": "Part-time designer for mobile app prototypes. Figma expertise required.",
		"company_website": "https://www.pixelworks.example.com",
		"company_email_address": "hello@pixelworks.example.com",
		"company_logo": "/assets/lms/images/course_card.jpeg",
	},
]

DEMO_APPLICATIONS = [
	{"user": "demo.alice@example.com", "job_title": "Frontend Developer"},
	{"user": "demo.bob@example.com", "job_title": "Data Analyst"},
]

DEMO_REVIEWS = [
	{"user": "demo.alice@example.com", "course_title": "Proteccio Certified Website Compliance Specialist (PD-MC01)", "rating": 0.85, "review": "Excellent course! The audit checklist helped me review a live website end to end."},
	{"user": "demo.bob@example.com", "course_title": "Proteccio Certified Website Compliance Specialist (PD-MC01)", "rating": 0.72, "review": "Very practical content. I mapped the data flows of my own site while following along."},
	{"user": "demo.carol@example.com", "course_title": "Proteccio Certified Data Protection Officer (PD-AC01)", "rating": 0.9, "review": "The DPO roadmap assignment was challenging but extremely rewarding."},
	{"user": "demo.carol@example.com", "course_title": "Proteccio Certified Privacy Notice Specialist (PD-MC03)", "rating": 0.8, "review": "Clear structure and helpful examples for drafting notices."},
	{"user": "demo.alice@example.com", "course_title": "Proteccio Certified Privacy Risk Assessment Specialist (PD-MC05)", "rating": 0.78, "review": "The scoring method for risk assessments is easy to reuse at work."},
]

DEMO_PROGRESS = [
	{"user": "demo.alice@example.com", "course_title": "Proteccio Certified Website Compliance Specialist (PD-MC01)", "limit": None},
	{"user": "demo.bob@example.com", "course_title": "Proteccio Certified Website Compliance Specialist (PD-MC01)", "limit": 3},
	{"user": "demo.carol@example.com", "course_title": "Proteccio Certified Data Protection Officer (PD-AC01)", "limit": None},
	{"user": "demo.carol@example.com", "course_title": "Proteccio Certified Privacy Notice Specialist (PD-MC03)", "limit": 2},
	{"user": "demo.alice@example.com", "course_title": "Proteccio Certified Privacy Risk Assessment Specialist (PD-MC05)", "limit": 1},
]

DEMO_ENROLLMENTS = [
	{"user": "demo.carol@example.com", "course_title": "Proteccio Certified Privacy Notice Specialist (PD-MC03)"},
	{"user": "demo.alice@example.com", "course_title": "Proteccio Certified Privacy Risk Assessment Specialist (PD-MC05)"},
	{"user": "demo.bob@example.com", "course_title": "Proteccio Certified Governance, Risk & Compliance Professional (PD-PC01)"},
]

OLD_COURSE_TITLES = [
	"A guide to Frappe Learning",
	"Complete Web Development Bootcamp",
	"Python for Data Science",
	"UI/UX Design Fundamentals",
]

OLD_BATCH_TITLES = ["Web Dev Bootcamp — July Cohort", "Data Science — Weekend Batch"]

OLD_PROGRAM_TITLES = ["Full-Stack Web Development Path", "Data Science Career Track"]

OLD_QUIZ_TITLES = ["Web Development Basics Quiz", "Python Data Science Quiz", "Design Principles Quiz", "Quiz Time", "Do you know Frappe Learning?"]

OLD_ASSIGNMENT_TITLES = ["Build a Personal Portfolio Page", "Python Data Analysis Task", "Design a Mobile App Screen"]


def create_demo_data():
	frappe.set_user("Administrator")
	users = {u["email"]: _create_user(u) for u in DEMO_USERS}
	for email in users:
		_set_password(email)
	categories = {
		name: _ensure_category(name)
		for name in ["Web Compliance", "Data Privacy", "Data Governance", "Risk & Compliance", "Compliance Management"]
	}

	courses = {}
	quizzes = {q["title"]: _create_quiz(q) for q in DEMO_QUIZZES}
	assignments = {a["title"]: _create_assignment(a) for a in DEMO_ASSIGNMENTS}

	for spec in DEMO_COURSES:
		courses[spec["title"]] = _create_course(spec, quizzes, assignments)

	for spec in DEMO_ASSIGNMENTS:
		_link_assignment_course(spec, courses)

	for prog in DEMO_PROGRAMS:
		_create_program(prog, courses)

	batches = {}
	for spec in DEMO_BATCHES:
		batches[spec["title"]] = _create_batch(spec, courses)

	for spec in DEMO_BATCHES:
		for student in spec["students"]:
			_enroll_in_batch(users[student], batches[spec["title"]])

	for spec in DEMO_ENROLLMENTS:
		_enroll(users[spec["user"]], courses[spec["course_title"]])

	for spec in DEMO_PROGRESS:
		_create_progress(courses[spec["course_title"]], users[spec["user"]], spec["limit"])

	for spec in DEMO_REVIEWS:
		_create_review(courses[spec["course_title"]], users[spec["user"]], spec["rating"], spec["review"])

	for spec in DEMO_JOBS:
		_create_job(spec)

	jobs_by_title = {j["job_title"]: _job_by_title(j["job_title"]) for j in DEMO_JOBS}
	for spec in DEMO_APPLICATIONS:
		_create_application(users[spec["user"]], jobs_by_title[spec["job_title"]])

	first_lesson = frappe.get_all(
		"Course Lesson",
		filters={"course": courses["Proteccio Certified Website Compliance Specialist (PD-MC01)"].name},
		limit=1,
		order_by="creation asc",
	)
	if first_lesson:
		_create_discussion(users["demo.alice@example.com"], first_lesson[0].name)

	update_course_statistics()
	frappe.db.set_single_value("LMS Settings", "demo_data_present", 1)
	frappe.db.commit()

	print(
		f"""
Demo data created successfully:
  Users: {len(users)} (instructor, evaluator, 3 students)
  Courses: {len(courses)}
  Chapters/Lessons: {frappe.db.count("Course Chapter", {"course": ["in", [c.name for c in courses.values()]]})} / {frappe.db.count("Course Lesson", {"course": ["in", [c.name for c in courses.values()]]})}
  Quizzes: {len(quizzes)} (questions: {frappe.db.count("LMS Question")})
  Assignments: {len(assignments)}
  Programs: {len(DEMO_PROGRAMS)}
  Batches: {len(batches)}
  Job opportunities: {len(DEMO_JOBS)}
  Job applications: {len(DEMO_APPLICATIONS)}
  Enrollments: {frappe.db.count("LMS Enrollment", {"member": ["in", [u["email"] for u in DEMO_USERS[2:]]]})}
  Reviews: {len(DEMO_REVIEWS)}

Login with password '{DEMO_PASSWORD}' for all demo users.
"""
	)


def delete_demo_data():
	frappe.set_user("Administrator")
	deleted = []

	def delete(doctype, name):
		try:
			frappe.delete_doc(doctype, name, force=1, ignore_missing=True)
			deleted.append((doctype, name))
		except Exception:
			frappe.log_error(frappe.get_traceback(), "demo data cleanup")

	for user in DEMO_USERS:
		email = user["email"]
		if frappe.db.exists("User", email):
			for doctype in [
				"LMS Assignment Submission",
				"LMS Course Progress",
				"LMS Enrollment",
				"LMS Batch Enrollment",
				"LMS Program Member",
			]:
				for name in frappe.get_all(doctype, {"member": email}, pluck="name"):
					delete(doctype, name)

	for spec in DEMO_APPLICATIONS:
		job = _job_by_title(spec["job_title"])
		if job:
			for name in frappe.get_all("LMS Job Application", {"job": job.name}, pluck="name"):
				delete("LMS Job Application", name)

	for spec in DEMO_JOBS:
		if frappe.db.exists("Job Opportunity", {"job_title": spec["job_title"]}):
			delete("Job Opportunity", _job_by_title(spec["job_title"]).name)

	for spec in DEMO_BATCHES:
		if frappe.db.exists("LMS Batch", {"title": spec["title"]}):
			delete("LMS Batch", frappe.db.get_value("LMS Batch", {"title": spec["title"]}))

	if frappe.db.exists("Course Evaluator", "demo.evaluator@example.com"):
		delete("Course Evaluator", "demo.evaluator@example.com")

	for spec in DEMO_PROGRAMS:
		if frappe.db.exists("LMS Program", {"title": spec["title"]}):
			delete("LMS Program", frappe.db.get_value("LMS Program", {"title": spec["title"]}))

	for spec in DEMO_ASSIGNMENTS:
		if frappe.db.exists("LMS Assignment", {"title": spec["title"]}):
			delete("LMS Assignment", frappe.db.get_value("LMS Assignment", {"title": spec["title"]}))

	for spec in DEMO_QUIZZES:
		quiz = frappe.db.get_value("LMS Quiz", {"title": spec["title"]})
		if quiz:
			for question in frappe.get_all("LMS Quiz Question", {"parent": quiz}, pluck="question"):
				delete("LMS Question", question)
			delete("LMS Quiz", quiz)

	for spec in DEMO_COURSES:
		course = frappe.db.get_value("LMS Course", {"title": spec["title"]})
		if not course:
			continue
		for doctype in ["LMS Enrollment", "LMS Course Progress", "LMS Course Review"]:
			for name in frappe.get_all(doctype, {"course": course}, pluck="name"):
				delete(doctype, name)
		for chapter in frappe.get_all("Course Chapter", {"course": course}, pluck="name"):
			for lesson in frappe.get_all("Course Lesson", {"chapter": chapter}, pluck="name"):
				for topic in frappe.get_all(
					"Discussion Topic", {"reference_doctype": "Course Lesson", "reference_docname": lesson},
					pluck="name",
				):
					delete("Discussion Topic", topic)
				delete("Course Lesson", lesson)
			delete("Course Chapter", chapter)
		delete("LMS Course", course)

	for title in OLD_ASSIGNMENT_TITLES:
		if frappe.db.exists("LMS Assignment", {"title": title}):
			delete("LMS Assignment", frappe.db.get_value("LMS Assignment", {"title": title}))

	for title in OLD_QUIZ_TITLES:
		quiz = frappe.db.get_value("LMS Quiz", {"title": title})
		if quiz:
			for question in frappe.get_all("LMS Quiz Question", {"parent": quiz}, pluck="question"):
				delete("LMS Question", question)
			delete("LMS Quiz", quiz)

	for title in OLD_PROGRAM_TITLES:
		program = frappe.db.get_value("LMS Program", {"title": title})
		if program:
			for member in frappe.get_all("LMS Program Member", {"parent": program}, pluck="name"):
				delete("LMS Program Member", member)
			delete("LMS Program", program)

	for title in OLD_BATCH_TITLES:
		if frappe.db.exists("LMS Batch", {"title": title}):
			delete("LMS Batch", frappe.db.get_value("LMS Batch", {"title": title}))

	for title in OLD_COURSE_TITLES:
		course = frappe.db.get_value("LMS Course", {"title": title})
		if not course:
			continue
		for doctype in ["LMS Enrollment", "LMS Course Progress", "LMS Course Review"]:
			for name in frappe.get_all(doctype, {"course": course}, pluck="name"):
				delete(doctype, name)
		for chapter in frappe.get_all("Course Chapter", {"course": course}, pluck="name"):
			for lesson in frappe.get_all("Course Lesson", {"chapter": chapter}, pluck="name"):
				for topic in frappe.get_all(
					"Discussion Topic", {"reference_doctype": "Course Lesson", "reference_docname": lesson},
					pluck="name",
				):
					delete("Discussion Topic", topic)
				delete("Course Lesson", lesson)
			delete("Course Chapter", chapter)
		delete("LMS Course", course)

	for user in DEMO_USERS:
		if frappe.db.exists("User", user["email"]):
			delete("User", user["email"])

	frappe.db.set_single_value("LMS Settings", "demo_data_present", 0)
	frappe.db.commit()
	print(f"Deleted {len(deleted)} demo documents.")


def _create_user(spec):
	email = spec["email"]
	if frappe.db.exists("User", email):
		return frappe.get_doc("User", email)
	return create_user(
		email=email,
		first_name=spec["first_name"],
		last_name=spec["last_name"],
		full_name=spec["full_name"],
		user_image=spec["user_image"],
		roles=spec["roles"],
	)


def _set_password(email):
	from frappe.utils.password import update_password

	if not frappe.db.get_value("User", email, "enabled"):
		return
	update_password(email, DEMO_PASSWORD)
	print(f"Password set for {email} -> {DEMO_PASSWORD}")


def _ensure_category(name):
	if frappe.db.exists("LMS Category", name):
		return frappe.get_doc("LMS Category", name)
	doc = frappe.new_doc("LMS Category")
	doc.category = name
	doc.save()
	return doc


def _create_course(spec, quizzes, assignments):
	title = spec["title"]
	if frappe.db.exists("LMS Course", {"title": title}):
		return frappe.get_doc("LMS Course", {"title": title})

	course = frappe.new_doc("LMS Course")
	course.update(
		{
			"title": title,
			"category": spec["category"],
			"tags": spec["tags"],
			"published": 1,
			"video_link": spec["video_link"],
			"short_introduction": spec["short_introduction"],
			"image": "/assets/lms/images/course_card.jpeg",
			"instructors": [{"instructor": "demo.instructor@example.com"}],
			"description": f"<p>{spec['short_introduction']}</p>",
		}
	)
	course.save()

	for chapter_spec in spec["chapters"]:
		chapter = _create_chapter(course, chapter_spec["title"])
		for lesson_spec in chapter_spec["lessons"]:
			_create_lesson(course, chapter, lesson_spec["title"], lesson_spec["blocks"], quizzes, assignments)

	return course


def _create_chapter(course, title):
	exists = frappe.db.exists("Course Chapter", {"course": course.name, "title": title})
	if exists:
		return frappe.get_doc("Course Chapter", exists)
	chapter = frappe.new_doc("Course Chapter")
	chapter.course = course.name
	chapter.title = title
	chapter.save()
	course.reload()
	course.append("chapters", {"chapter": chapter.name})
	course.save()
	return chapter


def _create_lesson(course, chapter, title, blocks, quizzes, assignments):
	exists = frappe.db.exists(
		"Course Lesson", {"course": course.name, "chapter": chapter.name, "title": title}
	)
	if exists:
		return frappe.get_doc("Course Lesson", exists)

	resolved_blocks = []
	for block in blocks:
		if block["type"] == "quiz":
			block = {"type": "quiz", "data": {"quiz": quizzes[block["data"]["quiz"]].name}}
		elif block["type"] == "assignment":
			block = {
				"type": "assignment",
				"data": {"assignment": assignments[block["data"]["assignment"]].name},
			}
		resolved_blocks.append(block)

	lesson = frappe.new_doc("Course Lesson")
	lesson.course = course.name
	lesson.chapter = chapter.name
	lesson.title = title
	lesson.content = json.dumps({"time": 1772449622100, "blocks": resolved_blocks, "version": "2.29.0"})
	lesson.save()

	chapter.reload()
	chapter.append("lessons", {"lesson": lesson.name})
	chapter.save()
	return lesson


def _create_question(spec):
	doc = frappe.new_doc("LMS Question")
	doc.update(
		{
			"question": spec["question"],
			"type": spec["type"],
			"option_1": spec.get("option_1"),
			"is_correct_1": spec.get("is_correct_1", 0),
			"option_2": spec.get("option_2"),
			"is_correct_2": spec.get("is_correct_2", 0),
			"option_3": spec.get("option_3"),
			"is_correct_3": spec.get("is_correct_3", 0),
			"possibility_1": spec.get("possibility_1"),
		}
	)
	doc.save()
	return doc


def _create_quiz(spec):
	title = spec["title"]
	if frappe.db.exists("LMS Quiz", {"title": title}):
		return frappe.get_doc("LMS Quiz", {"title": title})

	quiz = frappe.new_doc("LMS Quiz")
	quiz.update({"title": title, "passing_percentage": spec["passing_percentage"], "total_marks": 0})
	for key in ("scheduled_date", "scheduled_time"):
		if spec.get(key):
			quiz.set(key, spec[key])
	for question_spec in spec["questions"]:
		question = _create_question(question_spec)
		quiz.append("questions", {"question": question.name, "marks": question_spec.get("marks", 5)})
	quiz.save()
	return quiz


def _create_assignment(spec):
	title = spec["title"]
	if frappe.db.exists("LMS Assignment", {"title": title}):
		return frappe.get_doc("LMS Assignment", {"title": title})

	doc = frappe.new_doc("LMS Assignment")
	doc.update(
		{
			"title": title,
			"question": spec["question"],
			"type": spec["type"],
			"show_answer": spec["show_answer"],
			"answer": spec["answer"],
			"grade_assignment": 1,
		}
	)
	for key in ("scheduled_date", "scheduled_time"):
		if spec.get(key):
			doc.set(key, spec[key])
	course = frappe.db.get_value("LMS Course", {"title": spec["course_title"]})
	if course:
		doc.course = course
	doc.save()
	return doc


def _link_assignment_course(spec, courses):
	doc = frappe.get_doc("LMS Assignment", {"title": spec["title"]})
	course = courses[spec["course_title"]].name
	if doc.course != course:
		doc.course = course
		doc.save()


def _create_program(spec, courses):
	title = spec["title"]
	if frappe.db.exists("LMS Program", {"title": title}):
		return frappe.get_doc("LMS Program", {"title": title})

	doc = frappe.new_doc("LMS Program")
	doc.update({"title": title, "published": spec["published"], "enforce_course_order": spec["enforce_course_order"]})
	for course_title in spec["courses"]:
		doc.append("program_courses", {"course": courses[course_title].name})
	for member in spec["members"]:
		doc.append("program_members", {"member": member})
	doc.save()
	return doc


def _create_batch(spec, courses):
	title = spec["title"]
	if frappe.db.exists("LMS Batch", {"title": title}):
		return frappe.get_doc("LMS Batch", {"title": title})

	doc = frappe.new_doc("LMS Batch")
	doc.update(
		{
			"title": title,
			"description": spec["description"],
			"batch_details": spec["batch_details"],
			"category": spec["category"],
			"published": spec["published"],
			"seat_count": spec["seat_count"],
			"medium": spec["medium"],
			"allow_self_enrollment": spec["allow_self_enrollment"],
			"timezone": spec["timezone"],
			"start_date": frappe.utils.add_days(frappe.utils.today(), spec["start_day_offset"]),
			"end_date": frappe.utils.add_days(frappe.utils.today(), spec["end_day_offset"]),
			"start_time": spec["start_time"],
			"end_time": spec["end_time"],
			"instructors": [{"instructor": "demo.instructor@example.com"}],
		}
	)
	for course_spec in spec["courses"]:
		doc.append(
			"courses",
			{
				"course": courses[course_spec["course_title"]].name,
				"evaluator": _ensure_course_evaluator(course_spec["evaluator"]),
			},
		)
	doc.save()
	return doc


def _ensure_course_evaluator(email):
	if frappe.db.exists("Course Evaluator", email):
		return email
	doc = frappe.new_doc("Course Evaluator")
	doc.evaluator = email
	doc.save()
	return doc.name


def _enroll_in_batch(student, batch):
	if frappe.db.exists("LMS Batch Enrollment", {"member": student.name, "batch": batch.name}):
		return
	doc = frappe.new_doc("LMS Batch Enrollment")
	doc.member = student.name
	doc.batch = batch.name
	doc.save()


def _enroll(student, course):
	if frappe.db.exists("LMS Enrollment", {"member": student.name, "course": course.name}):
		return
	doc = frappe.new_doc("LMS Enrollment")
	doc.member = student.name
	doc.course = course.name
	doc.save()


def _create_progress(course, student, limit=None):
	lessons = frappe.get_all(
		"Course Lesson",
		{"course": course.name},
		pluck="name",
		limit=limit,
		order_by="creation asc",
	)
	for lesson in lessons:
		exists = frappe.db.exists(
			"LMS Course Progress", {"member": student.name, "lesson": lesson, "course": course.name}
		)
		if exists:
			continue
		doc = frappe.new_doc("LMS Course Progress")
		doc.member = student.name
		doc.lesson = lesson
		doc.course = course.name
		doc.status = "Complete"
		doc.save()

	progress = get_course_progress(course.name, student.name)
	frappe.db.set_value(
		"LMS Enrollment", {"member": student.name, "course": course.name}, "progress", progress
	)


def _create_review(course, student, rating, text):
	exists = frappe.db.exists("LMS Course Review", {"owner": student.name, "course": course.name})
	if exists:
		return
	frappe.session.user = student.name
	review = frappe.new_doc("LMS Course Review")
	review.course = course.name
	review.rating = rating
	review.review = text
	review.save()
	frappe.set_user("Administrator")


def _create_job(spec):
	if frappe.db.exists("Job Opportunity", {"job_title": spec["job_title"]}):
		return _job_by_title(spec["job_title"])
	doc = frappe.new_doc("Job Opportunity")
	doc.update(
		{
			"job_title": spec["job_title"],
			"company_name": spec["company_name"],
			"location": spec["location"],
			"country": spec["country"],
			"type": spec["type"],
			"status": spec["status"],
			"description": spec["description"],
			"company_website": spec["company_website"],
			"company_email_address": spec["company_email_address"],
			"company_logo": spec["company_logo"],
		}
	)
	doc.save()
	return doc


def _job_by_title(title):
	return frappe.get_doc("Job Opportunity", {"job_title": title})


def _create_application(user, job):
	if frappe.db.exists("LMS Job Application", {"user": user.name, "job": job.name}):
		return
	resume_path = frappe.utils.get_site_path("public", "files", "demo_resume.pdf")
	if not os.path.exists(resume_path):
		with open(resume_path, "wb") as f:
			f.write(b"%PDF-1.4\nDemo resume for LMS testing.\n")
	doc = frappe.new_doc("LMS Job Application")
	doc.user = user.name
	doc.job = job.name
	doc.resume = "/files/demo_resume.pdf"
	doc.save()


def _create_discussion(student, lesson):
	frappe.session.user = student.name
	topic = create_discussion_topic("Course Lesson", lesson)
	reply = frappe.new_doc("Discussion Reply")
	reply.topic = topic.name
	reply.reply = "Great lesson! When is the next one coming?"
	reply.save()
	frappe.set_user("Administrator")
