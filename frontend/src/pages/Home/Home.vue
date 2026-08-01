<template>
	<div class="w-full px-5 pt-8 pb-14 sm:px-8 lg:px-10">
		<div class="mx-auto w-full max-w-6xl">
			<div class="flex items-start justify-end gap-4">
				<button
					v-if="!isAdmin"
					type="button"
					@click="showStreakModal = true"
					:aria-label="
						__('View learning streak: {0} days').format(
							streakInfo.data?.current_streak || 0
						)
					"
					class="flex shrink-0 cursor-pointer items-center gap-x-1.5 rounded-lg bg-surface-amber-2 px-3 py-1.5 transition-colors duration-200 hover:bg-surface-amber-3"
				>
					<span> 🔥 </span>
					<span class="text-ink-gray-9">
						{{ streakInfo.data?.current_streak }}
					</span>
				</button>
			</div>

			<div class="mt-8 grid grid-cols-1 gap-3.5 sm:grid-cols-2 xl:grid-cols-3">
				<RouterLink
					v-for="item in visibleLinks"
					:key="item.label"
					:to="{ name: item.route }"
					class="group flex items-center gap-3.5 rounded-lg border border-outline-gray-2 bg-surface-base p-4 shadow-sm transition-all duration-200 ease-in-out hover:-translate-y-px hover:border-surface-green-3 hover:shadow-md focus:outline-none focus-visible:ring-2 focus-visible:ring-[#16A34A]/30"
				>
					<span
						class="grid size-9 shrink-0 place-items-center rounded-lg bg-surface-green-1 text-[#16A34A]"
					>
						<component :is="item.icon" class="size-[18px] stroke-1.5" />
					</span>
					<span class="min-w-0 flex-1">
						<span
							class="block truncate text-[15px] font-semibold leading-5 text-ink-gray-9"
						>
							{{ __(item.label) }}
						</span>
						<span
							class="mt-0.5 block truncate text-[13px] leading-4 text-ink-gray-6"
						>
							{{ __(item.description) }}
						</span>
					</span>
					<ArrowUpRight
						class="size-4 shrink-0 text-ink-gray-4 transition-all duration-200 ease-in-out group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-[#16A34A]"
					/>
				</RouterLink>
			</div>

			<section
				class="mt-8 overflow-hidden rounded-lg border border-outline-gray-2 bg-surface-base shadow-sm"
			>
				<header
					class="flex items-center justify-between gap-4 border-b border-outline-gray-1 px-5 py-4"
				>
					<h2
						class="text-[15px] font-semibold leading-5 text-ink-gray-9"
					>
						{{ __('Recently Added Lessons') }}
					</h2>
					<RouterLink
						:to="{ name: 'Courses' }"
						class="text-[13px] font-medium text-[#16A34A] transition-colors duration-200 hover:text-[#15803D]"
					>
						{{ __('View all') }}
					</RouterLink>
				</header>
				<ul
					v-if="recentLessonsWithCourses.length"
					class="divide-y divide-outline-gray-1"
				>
					<li
						v-for="lesson in recentLessonsWithCourses"
						:key="lesson.name"
					>
						<RouterLink
							:to="lessonRoute(lesson)"
							class="group flex items-center gap-4 px-5 py-3.5 transition-colors duration-200 ease-in-out hover:bg-surface-gray-1"
						>
							<span
								class="grid size-11 shrink-0 place-items-center rounded-lg bg-surface-green-1 text-[#16A34A]"
							>
								<BookOpen class="size-5 stroke-1.5" />
							</span>
							<span class="min-w-0 flex-1">
								<span
									class="block truncate text-[15px] font-medium leading-5 text-ink-gray-9 transition-colors duration-200 group-hover:text-[#16A34A]"
								>
									{{ lesson.title }}
								</span>
								<span
									class="mt-0.5 block truncate text-[13px] leading-4 text-ink-gray-6"
								>
									{{ addedLabel(lesson) }}
								</span>
							</span>
							<ChevronRight
								class="size-4 shrink-0 text-ink-gray-4 transition-all duration-200 ease-in-out group-hover:translate-x-0.5 group-hover:text-[#16A34A]"
							/>
						</RouterLink>
					</li>
				</ul>
				<div
					v-else-if="recentLessons.loading && !recentLessons.data"
					class="flex items-center justify-center px-5 py-10"
				>
					<LoadingIndicator class="size-5 text-ink-gray-5" />
				</div>
				<div
					v-else
					class="flex items-center gap-3 px-5 py-8 text-[13px] text-ink-gray-6"
				>
					<BookOpen class="size-4 shrink-0 stroke-1.5" />
					{{ __('No lessons added yet') }}
				</div>
			</section>
		</div>
	</div>
	<Streak v-model="showStreakModal" :streakInfo="streakInfo" />
</template>
<script setup lang="ts">
import { computed, inject, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import {
	ArrowUpRight,
	BookOpen,
	BookOpenText,
	CalendarDays,
	ChevronRight,
	CircleHelp,
	GraduationCap,
	Pencil,
	Route,
	TrendingUp,
	Users,
} from 'lucide-vue-next'
import { createResource, LoadingIndicator, usePageMeta } from 'frappe-ui'
import { sessionStore } from '@/stores/session'
import { useSettings } from '@/stores/settings'
import Streak from '@/pages/Home/Streak.vue'

const user = inject<any>('$user')
const dayjs = inject('$dayjs')
const { brand } = sessionStore()
const { programs } = useSettings()
const showStreakModal = ref(false)

const isAdmin = computed(() => {
	return (
		user.data?.is_moderator ||
		user.data?.is_instructor ||
		user.data?.is_evaluator
	)
})

const canViewPrograms = computed(() => {
	if (!user.data) return false
	if (user.data.is_moderator || user.data.is_instructor) return true
	return (
		programs.data?.enrolled?.length > 0 ||
		programs.data?.published?.length > 0
	)
})

const links = [
	{
		label: 'Courses',
		description: 'Browse, enroll, and continue learning',
		route: 'Courses',
		icon: BookOpen,
	},
	{
		label: 'Programs',
		description: 'Explore programs and learning paths',
		route: 'Programs',
		icon: Route,
	},
	{
		label: 'Batches',
		description: 'Join cohort-based classes and live sessions',
		route: 'Batches',
		icon: Users,
	},
	{
		label: 'Certifications',
		description: 'Explore certifications by level',
		route: 'Certifications',
		icon: GraduationCap,
	},
	{
		label: 'Statistics',
		description: 'Track progress, engagement, and insights',
		route: 'Statistics',
		icon: TrendingUp,
	},
	{
		label: 'Quizzes',
		description: 'Create and manage quizzes',
		route: 'Quizzes',
		icon: CircleHelp,
		adminOnly: true,
	},
	{
		label: 'Assignments',
		description: 'Create and review assignments',
		route: 'Assignments',
		icon: Pencil,
		adminOnly: true,
	},
	{
		label: 'Schedule',
		description: 'Plan quizzes and assignments on a calendar',
		route: 'Schedule',
		icon: CalendarDays,
		adminOnly: true,
	},
	{
		label: 'User Guide',
		description: 'Step-by-step guide to use and manage everything',
		route: 'UserGuide',
		icon: BookOpenText,
	},
]

const visibleLinks = computed(() => {
	return links.filter((link) => {
		if (link.adminOnly && !isAdmin.value) return false
		if (link.label === 'Programs' && !canViewPrograms.value) return false
		return true
	})
})

const streakInfo = createResource({
	url: 'lms.lms.api.get_streak_info',
	auto: true,
})

const recentLessons = createResource({
	url: 'frappe.client.get_list',
	makeParams: () => ({
		doctype: 'Course Lesson',
		fields: ['name', 'title', 'course', 'chapter', 'creation'],
		order_by: 'creation desc',
		limit_page_length: 6,
	}),
	auto: true,
})

const lessonCourseNames = () =>
	[...new Set((recentLessons.data || []).map((l) => l.course).filter(Boolean))]

const lessonChapterNames = () =>
	[...new Set((recentLessons.data || []).map((l) => l.chapter).filter(Boolean))]

const recentLessonCourses = createResource({
	url: 'frappe.client.get_list',
	makeParams: () => ({
		doctype: 'LMS Course',
		filters: { name: ['in', lessonCourseNames()] },
		fields: ['name', 'title'],
		limit_page_length: 0,
	}),
	auto: false,
})

const chapterRefs = createResource({
	url: 'frappe.client.get_list',
	makeParams: () => ({
		doctype: 'Chapter Reference',
		parent: 'LMS Course',
		filters: { parent: ['in', lessonCourseNames()] },
		fields: ['parent', 'chapter', 'idx'],
		limit_page_length: 0,
	}),
	auto: false,
})

const lessonRefs = createResource({
	url: 'frappe.client.get_list',
	makeParams: () => ({
		doctype: 'Lesson Reference',
		parent: 'Course Chapter',
		filters: { parent: ['in', lessonChapterNames()] },
		fields: ['parent', 'lesson', 'idx'],
		limit_page_length: 0,
	}),
	auto: false,
})

watch(recentLessons, (resource) => {
	if (!resource.data?.length) return
	recentLessonCourses.submit()
	chapterRefs.submit()
	lessonRefs.submit()
})

interface RecentLesson {
	name: string
	title: string
	course: string
	chapter: string
	creation: string
	courseTitle?: string
	chapterNumber?: number
	lessonNumber?: number
}

const recentLessonsWithCourses = computed<RecentLesson[]>(() => {
	const titles = Object.fromEntries(
		(recentLessonCourses.data || []).map((c) => [c.name, c.title])
	)
	const chapterNumber = Object.fromEntries(
		(chapterRefs.data || []).map((r) => [r.chapter, r.idx])
	)
	const lessonNumber = Object.fromEntries(
		(lessonRefs.data || []).map((r) => [r.lesson, r.idx])
	)
	return (recentLessons.data || []).map((lesson) => ({
		...lesson,
		courseTitle: titles[lesson.course] || lesson.course,
		chapterNumber: chapterNumber[lesson.chapter],
		lessonNumber: lessonNumber[lesson.name],
	}))
})

const lessonRoute = (lesson: RecentLesson) => {
	if (lesson.chapterNumber != null && lesson.lessonNumber != null) {
		return {
			name: 'Lesson',
			params: {
				courseName: lesson.course,
				chapterNumber: `${lesson.chapterNumber}`,
				lessonNumber: `${lesson.lessonNumber}`,
			},
		}
	}
	return { name: 'CourseDetail', params: { courseName: lesson.course } }
}

const addedLabel = (lesson: RecentLesson) => {
	const added = __('Added {0}').format(
		dayjs(lesson.creation).format('MMM D, YYYY')
	)
	if (!lesson.courseTitle) return added
	return `${added} · ${__('Course: {0}').format(lesson.courseTitle)}`
}

usePageMeta(() => {
	return {
		title: __('LMS'),
		icon: brand.favicon,
	}
})
</script>
