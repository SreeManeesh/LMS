<template>
	<div class="px-5 pt-4">
		<BackButton />
	</div>
	<ListPage
		:breadcrumbs="breadcrumbs"
		:title="__('All Batches')"
		:rows="batches.data || []"
		:loading="batches.list.loading"
		:total-count="batchCount"
		:has-next-page="batches.hasNextPage"
		v-model:page-length="pageLength"
		:page-length-selector="false"
		empty-name="Batches"
		empty-icon="lucide-users"
		@load-more="batches.next()"
	>
		<template #actions>
			<Dropdown
				v-if="canCreateBatch()"
				:options="[
					{
						label: __('New Batch'),
						icon: 'lucide-users',
						onClick() {
							showBatchModal = true
						},
					},
					{
						label: __('Import Batch'),
						icon: 'lucide-upload',
						onClick() {
							router.push({
								name: 'NewDataImport',
								params: { doctype: 'LMS Batch' },
							})
						},
					},
				]"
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
				class="w-full sm:min-w-40"
				@input="updateBatches()"
			>
				<template #prefix>
					<span class="lucide-search size-4 text-ink-gray-5" />
				</template>
			</FormControl>
			<ClearableCombobox
				v-if="categories.length"
				v-model="currentCategory"
				:options="categories.filter((c) => c.value)"
				:placeholder="__('Category')"
				class="w-full sm:w-auto"
				@update:modelValue="updateBatches()"
			/>
		</template>

		<template #card="{ row }">
			<router-link
				:to="{ name: 'BatchDetail', params: { batchName: row.name } }"
			>
				<BatchCard :batch="row" />
			</router-link>
		</template>
	</ListPage>

	<NewBatchModal
		v-if="showBatchModal"
		v-model="showBatchModal"
		:batches="batches"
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
import { computed, inject, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { sessionStore } from '@/stores/session'
import BatchCard from '@/pages/Batches/components/BatchCard.vue'
import ListPage from '@/components/Layouts/ListPage.vue'
import BackButton from '@/components/BackButton.vue'
import NewBatchModal from '@/pages/Batches/components/NewBatchModal.vue'

const user = inject('$user')
const dayjs = inject('$dayjs')
const { brand } = sessionStore()
const start = ref(0)
const categories = ref([])
const currentCategory = ref(null)
const title = ref('')
const filters = ref({})
const is_student = computed(() => user.data?.is_student)
const orderBy = ref('start_date')
const readOnlyMode = window.read_only_mode
const router = useRouter()
const showBatchModal = ref(false)

onMounted(() => {
	setFiltersFromQuery()
	updateBatches()
	categories.value = [
		{
			label: '',
			value: null,
		},
	]
})

const setFiltersFromQuery = () => {
	let queries = new URLSearchParams(location.search)
	title.value = queries.get('title') || ''
	currentCategory.value = queries.get('category') || null
}

const batches = createListResource({
	doctype: 'LMS Batch',
	url: 'lms.lms.utils.get_batches',
	cache: ['batches', user.data?.name],
	pageLength: 24,
	start: start.value,
})

const pageLength = computed({
	get: () => batches.pageLength,
	set: (value) => {
		// reload() ignores pageLength while start > 0 and refetches the rows
		// already loaded, so a size change after Load More would do nothing.
		batches.update({ pageLength: value, start: 0 })
		batches.reload()
	},
})

const setCategories = (data) => {
	let allCategories = data.map((batch) => batch.category)
	allCategories = allCategories.filter(
		(category, index) => allCategories.indexOf(category) === index && category
	)
	if (categories.value.length <= allCategories.length) {
		updateCategories(data)
	}
}

// Upcoming/archived (start date vs now) and student visibility are settled in
// Python rather than in the query, so only the endpoint that resolves them can
// say how many batches the filters really hold.
const batchCountResource = createResource({
	url: 'lms.lms.utils.get_batch_count',
	makeParams: () => ({ filters: filters.value }),
	onError: (error) => {
		console.error(error)
	},
})

const batchCount = computed(() => batchCountResource.data ?? null)

const updateBatches = () => {
	updateFilters()
	batches.update({
		filters: filters.value,
		orderBy: orderBy.value,
	})
	batches.reload().then((data) => {
		setCategories(data)
	})
	// Nothing orders the responses, so a slow count for a tab the user has
	// left would overwrite the current one.
	batchCountResource.abort()
	batchCountResource.submit()
}

const updateFilters = () => {
	updateCategoryFilter()
	updateTitleFilter()
	updatePublishFilter()
	setQueryParams()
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

const updatePublishFilter = () => {
	// Students see what is ahead of them; everyone else sees every published
	// batch, archived ones included.
	if (!user.data || is_student.value) {
		filters.value['start_date'] = ['>=', dayjs().format('YYYY-MM-DD')]
	}
	filters.value['published'] = 1
}

const setQueryParams = () => {
	let queries = new URLSearchParams(location.search)
	let filterKeys = {
		title: title.value,
		category: currentCategory.value,
	}

	Object.keys(filterKeys).forEach((key) => {
		if (filterKeys[key]) {
			queries.set(key, filterKeys[key])
		} else {
			queries.delete(key)
		}
	})

	history.replaceState(
		{},
		'',
		`${location.pathname}${queries.size > 0 ? `?${queries.toString()}` : ''}`
	)
}

const updateCategories = (data) => {
	data.forEach((batch) => {
		if (
			batch.category &&
			!categories.value.find((category) => category.value === batch.category)
		)
			categories.value.push({
				label: batch.category,
				value: batch.category,
			})
	})
}

const canCreateBatch = () => {
	if (readOnlyMode) return false
	if (
		user.data?.is_moderator ||
		user.data?.is_instructor ||
		user.data?.is_evaluator
	)
		return true
	return false
}

const breadcrumbs = computed(() => [
	{
		label: __('Batches'),
		route: { name: 'Batches' },
	},
])

usePageMeta(() => {
	return {
		title: __('Batches'),
		icon: brand.favicon,
	}
})
</script>
