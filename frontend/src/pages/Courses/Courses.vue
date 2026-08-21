<template>
	<div class="px-5 pt-4">
		<BackButton />
	</div>
	<ListPage
		:breadcrumbs="breadcrumbs"
		:title="__('All Courses')"
		:rows="courses.data || []"
		:loading="courses.list.loading || reloading"
		:total-count="courseCount"
		:has-next-page="courses.hasNextPage"
		v-model:page-length="pageLength"
		empty-name="Courses"
		empty-icon="lucide-book-open"
		@load-more="courses.next()"
	>
		<template #actions>
			<Dropdown
				placement="right"
				side="bottom"
				v-if="canCreateCourse()"
				:options="courseMenu"
			>
				<template v-slot="{ open }">
					<Button variant="solid">
						<template #prefix>
							<span class="lucide-plus size-4" />
						</template>
						{{ __('Create') }}
						<template #suffix>
							<span
								:class="[
									'lucide-chevron-down ms-1 size-4 transform transition-transform',
									open ? 'rotate-180' : '',
								]"
							/>
						</template>
					</Button>
				</template>
			</Dropdown>
		</template>

		<template #filters>
			<FormControl
				v-model="title"
				:placeholder="__('Search')"
				:aria-label="__('Search')"
				type="text"
				class="w-full sm:min-w-40 lg:w-32 lg:min-w-0 xl:w-40"
				@input="updateCourses()"
			>
				<template #prefix>
					<span class="lucide-search size-4 text-ink-gray-5" />
				</template>
			</FormControl>
			<ClearableCombobox
				v-if="categories.data?.length"
				v-model="currentCategory"
				:options="categories.data.filter((c) => c.value)"
				:placeholder="__('Category')"
				@update:modelValue="updateCourses()"
				class="w-full sm:w-auto"
			/>
			<div
				class="flex w-full items-center gap-1 rounded-[10px] border border-[#DDE5ED] bg-white p-1 sm:w-auto"
			>
				<button
					v-for="option in courseTypeOptions"
					:key="option.value"
					type="button"
					class="rounded-[8px] px-3 py-1.5 text-sm font-semibold transition-colors duration-150"
					:class="
						courseType === option.value
							? 'bg-[#132D63] text-white shadow-[0_2px_6px_rgba(19,45,99,0.25)]'
							: 'text-[#57708F] hover:bg-[#F0F4F9] hover:text-[#132D63]'
					"
					@click="
						courseType = courseType === option.value ? null : option.value;
						updateCourses()
					"
				>
					{{ option.label }}
				</button>
			</div>
		</template>

		<template #card="{ row }">
			<router-link
				:to="{ name: 'CourseDetail', params: { courseName: row.name } }"
			>
				<CourseCard :course="row" />
			</router-link>
		</template>
	</ListPage>

	<NewCourseModal
		v-if="showCourseModal"
		v-model="showCourseModal"
		:courses="courses"
	/>

	<CourseImportModal
		v-if="showCourseImportModal"
		v-model="showCourseImportModal"
	/>
</template>
<script setup>
import {
	Button,
	createListResource,
	createResource,
	Dropdown,
	FormControl,
	usePageMeta,
} from 'frappe-ui'
import ClearableCombobox from '@/components/Controls/ClearableCombobox.vue'
import ListPage from '@/components/Layouts/ListPage.vue'
import { computed, inject, onMounted, ref } from 'vue'
import { sessionStore } from '@/stores/session'
import { canCreateCourse } from '@/utils'
import CourseCard from '@/components/CourseCard.vue'
import BackButton from '@/components/BackButton.vue'
import { useRouter } from 'vue-router'
import NewCourseModal from '@/pages/Courses/NewCourseModal.vue'
import CourseImportModal from '@/pages/Courses/CourseImportModal.vue'

const user = inject('$user')
const start = ref(0)
const currentCategory = ref(null)
const title = ref('')
const courseType = ref(null)
const filters = ref({})
const { brand } = sessionStore()
const router = useRouter()
const showCourseModal = ref(false)
const showCourseImportModal = ref(false)

const courseTypeOptions = computed(() => [
	{ label: __('Free'), value: 'Free' },
	{ label: __('Paid'), value: 'Paid' },
	{ label: __('Featured'), value: 'Featured' },
])

onMounted(() => {
	setFiltersFromQuery()
	updateCourses()
})

const setFiltersFromQuery = () => {
	let queries = new URLSearchParams(location.search)
	title.value = queries.get('title') || ''
	currentCategory.value = queries.get('category') || null
	courseType.value = queries.get('type') || null
	if (queries.get('newCourse') == '1') {
		showCourseModal.value = true
	}
}

const courses = createListResource({
	doctype: 'LMS Course',
	url: 'lms.lms.utils.get_courses',
	cache: ['courses', user.data?.name],
	pageLength: 24,
	start: start.value,
})

// The tabs filter on `enrolled`, `created` and `live`, which are not fields,
// so `frappe.client.get_count` cannot answer this — only the endpoint that
// resolves them can. Without it the footer can say how many rows it has but
// not how many there are.
const courseCountResource = createResource({
	url: 'lms.lms.utils.get_course_count',
	makeParams: () => ({ filters: filters.value }),
	onError: (error) => {
		console.error(error)
	},
})

const courseCount = computed(() => courseCountResource.data ?? null)

const getCourseCount = () => {
	// Same sequencing hazard as the list: nothing orders the responses, so a
	// slow count for filters the user has left would overwrite the current one.
	courseCountResource.abort()
	courseCountResource.submit()
}

// `list.loading` goes false mid-request: the aborted fetch's tail resolves
// after the new reload() has started and clears the flag for it, so the empty
// state flashes until the reload lands.
const reloading = ref(false)

const reloadCourses = async () => {
	reloading.value = true
	try {
		await courses.reload()
	} finally {
		reloading.value = false
	}
}

const pageLength = computed({
	get: () => courses.pageLength,
	set: (value) => {
		// reload() refetches only the rows already loaded when start > 0, so
		// without rewinding to the first page a bigger page size changes nothing.
		courses.update({ pageLength: value, start: 0 })
		reloadCourses()
	},
})

const categories = createListResource({
	doctype: 'LMS Category',
	url: 'lms.lms.utils.get_course_categories',
	cache: ['course_categories'],
	auto: true,
})

const updateCourses = () => {
	updateFilters()
	// createResource keeps no request sequence: every response assigns
	// `data`, so a slow fetch for filters the user has already left repaints
	// the list with the wrong courses seconds later. Cancel it first — an
	// aborted fetch is swallowed and never reaches the list.
	courses.list.abort()
	courses.update({
		filters: filters.value,
	})
	reloadCourses()
	getCourseCount()
}

const updateFilters = () => {
	updateCategoryFilter()
	updateTitleFilter()
	updateCourseTypeFilter()
	filters.value['published'] = 1
	setQueryParams()
}

const updateCourseTypeFilter = () => {
	if (courseType.value) {
		filters.value['course_type'] = courseType.value
	} else {
		delete filters.value['course_type']
	}
}

const updateCategoryFilter = () => {
	if (currentCategory.value) {
		filters.value['category'] = currentCategory.value
	} else {
		delete filters.value['category']
	}
}

const updateTitleFilter = () => {
	if (title.value) {
		filters.value['title'] = ['like', `%${title.value}%`]
	} else {
		delete filters.value['title']
	}
}

const setQueryParams = () => {
	let queries = new URLSearchParams(location.search)
	let filterKeys = {
		title: title.value,
		category: currentCategory.value,
		type: courseType.value,
	}

	Object.keys(filterKeys).forEach((key) => {
		if (filterKeys[key]) {
			queries.set(key, filterKeys[key])
		} else {
			queries.delete(key)
		}
	})

	let queryString = ''
	if (queries.toString()) {
		queryString = `?${queries.toString()}`
	}

	history.replaceState({}, '', `${location.pathname}${queryString}`)
}

const courseMenu = computed(() => {
	return [
		{
			label: __('New Course'),
			icon: 'lucide-book-open',
			onClick() {
				showCourseModal.value = true
			},
		},
		{
			label: __('Import via Data Import Tool'),
			icon: 'lucide-upload',
			onClick() {
				router.push({
					name: 'NewDataImport',
					params: { doctype: 'LMS Course' },
				})
			},
		},
		{
			label: __('Import via ZIP'),
			icon: 'lucide-folder-plus',
			onClick() {
				showCourseImportModal.value = true
			},
		},
	]
})

const breadcrumbs = computed(() => [
	{
		label: __('Courses'),
		route: { name: 'Courses' },
	},
])

usePageMeta(() => {
	return {
		title: __('Courses'),
		icon: brand.favicon,
	}
})
</script>
