import { ChapterReference } from './ChapterReference'
import { CourseInstructor } from './CourseInstructor'
import { RelatedCourses } from './RelatedCourses'

export interface LMSCourse {
	creation: string
	name: string
	modified: string
	owner: string
	modified_by: string
	docstatus: 0 | 1 | 2
	parent?: string
	parentfield?: string
	parenttype?: string
	idx?: number
	/**	Title : Data	*/
	title: string
	/**	Description : Text Editor	*/
	description: string
	/**	Published : Check	*/
	published?: 0 | 1
	/**	Video Embed Link : Data	*/
	video_link?: string
	/**	Short Introduction : Small Text	*/
	short_introduction: string
	/**	Disable Self Learning : Check	*/
	disable_self_learning?: 0 | 1
	/**	Preview Image : Attach Image	*/
	image?: string
	/**	Tags : Data	*/
	tags?: string
	/**	Upcoming : Check	*/
	upcoming?: 0 | 1
	/**	Chapters : Table - Chapter Reference	*/
	chapters?: ChapterReference[]
	/**	Instructors : Table MultiSelect - Course Instructor	*/
	instructors: CourseInstructor[]
	/**	Completion Certificate : Check	*/
	enable_certification?: 0 | 1
	/**	License : Select	*/
	license?:
		| 'All Rights Reserved'
		| 'CC BY'
		| 'CC BY-SA'
		| 'CC BY-NC'
		| 'CC BY-NC-SA'
		| 'CC BY-ND'
		| 'CC BY-NC-ND'
		| 'Public Domain'
		| 'Custom'
	/**	License URL : Data	*/
	license_url?: string
	/**	Related Courses : Table - Related Courses	*/
	related_courses?: RelatedCourses[]
	/**	Status : Select	*/
	status?: 'In Progress' | 'Under Review' | 'Approved'
	/**	Currency : Link - Currency	*/
	currency?: string
	/**
	 * Course Type : Select
	 *
	 * The source of truth for whether a course charges for enrollment. The
	 * backend re-derives the legacy `paid_course` flag from this on every save,
	 * so a change to paid/free has to be written here or it is discarded.
	 */
	course_type?: 'Free' | 'Paid' | 'Featured'
	/**	Paid Course : Check	*/
	paid_course?: 0 | 1
	/**	Amount : Currency	*/
	course_price?: number
	/**	Amount (USD) : Currency - If you set an amount here, then the USD equivalent setting will not get applied.	*/
	amount_usd?: number
	/**	Published On : Date	*/
	published_on?: string
	/**	Featured : Check	*/
	featured?: 0 | 1
	/**	Category : Link - LMS Category	*/
	category?: string
	/**	Enrollments : Int	*/
	enrollments?: number
	/**	Lessons : Int	*/
	lessons?: number
	/**	Rating : Data	*/
	rating?: string
	/**	Paid Certificate : Check	*/
	paid_certificate?: 0 | 1
	/**	Evaluator : Link - Course Evaluator	*/
	evaluator?: string
	/**	Color : Select	*/
	card_gradient?:
		| 'Red'
		| 'Blue'
		| 'Green'
		| 'Amber'
		| 'Cyan'
		| 'Orange'
		| 'Pink'
		| 'Purple'
		| 'Teal'
		| 'Violet'
		| 'Yellow'
		| 'Gray'
	/**	Timezone : Data	*/
	timezone?: string
	/**	Notification Sent : Check	*/
	notification_sent?: 0 | 1
	/**	Override Global Certificate Settings : Check	*/
	override_certificate_settings?: 0 | 1
	/**	Enable Automatic Course Certificates : Check	*/
	enable_course_certificates?: 0 | 1
	/**	Enable Automatic Chapter Certificates : Check	*/
	enable_chapter_certificates?: 0 | 1
	/**	Enable Automatic Lesson Certificates : Check	*/
	enable_lesson_certificates?: 0 | 1
	/**	Enable Automatic Unit Certificates : Check	*/
	enable_unit_certificates?: 0 | 1
	/**	Certificate Logo Override : Attach Image	*/
	certificate_logo?: string
	/**	Certificate Signature Override : Attach Image	*/
	certificate_signature?: string
	/**	Certificate Stamp Override : Attach Image	*/
	certificate_stamp?: string
	/**	Course Certificate Template Override : Link - Print Format	*/
	course_certificate_template?: string
	/**	Chapter Certificate Template Override : Link - Print Format	*/
	chapter_certificate_template?: string
	/**	Lesson Certificate Template Override : Link - Print Format	*/
	lesson_certificate_template?: string
	/**	Unit Certificate Template Override : Link - Print Format	*/
	unit_certificate_template?: string
}
