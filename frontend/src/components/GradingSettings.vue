<template>
	<div class="mx-auto max-w-5xl space-y-6">
		<!-- Configuration editor -->
		<div
			class="min-h-[700px] border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs flex flex-col"
		>
			<div class="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
				<div>
					<h2 class="text-lg font-bold text-slate-900">
						{{ __('Course Grading') }}
					</h2>
					<p class="text-sm text-slate-500">
						{{ __('Weights must total 100%, droppable ≤ total, min < max for every band, and at least one pass band.') }}
					</p>
				</div>
				<Button variant="solid" size="sm" :loading="saving" @click="saveConfig">
					{{ __('Save Grading Config') }}
				</Button>
			</div>

			<div class="space-y-6 p-5">
				<div class="grid grid-cols-1 sm:grid-cols-2 gap-5">
					<div class="rounded-lg border border-slate-200 p-4">
						<BooleanSwitch
							v-model="config.grading_enabled"
							:label="__('Enable course grading')"
							:description="__('Computes an overall course grade from weighted assignment categories.')"
						/>
					</div>
					<div class="rounded-lg border border-slate-200 p-4">
						<FormControl
							v-model.number="config.grace_period_minutes"
							:label="__('Grace period (minutes)')"
							type="number"
							:description="__('Extends every assignment deadline by this many minutes.')"
						/>
					</div>
				</div>

				<!-- Assignment types -->
				<div class="rounded-lg border border-slate-200 p-4">
					<div class="mb-3 flex items-center justify-between">
						<h3 class="text-sm font-semibold text-slate-800">
							{{ __('Assignment types') }}
						</h3>
						<Badge :theme="weightsTheme" size="sm">
							{{ weightsLabel }}
						</Badge>
					</div>
					<div class="overflow-x-auto">
						<table class="w-full text-sm">
							<thead>
								<tr class="text-left text-slate-500">
									<th class="py-1.5 pr-2 font-medium">{{ __('Title') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Abbr.') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Weight %') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Total') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Droppable') }}</th>
									<th class="py-1.5 font-medium"></th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="(at, index) in config.assignment_types" :key="index" class="border-t border-slate-100">
									<td class="py-1.5 pr-2">
										<input v-model="at.title" class="type-input" :placeholder="__('e.g. Homework')" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model="at.abbreviation" class="type-input type-input-sm" :placeholder="__('HW')" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model.number="at.weight" type="number" class="type-input type-input-sm" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model.number="at.total_count" type="number" class="type-input type-input-sm" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model.number="at.droppable_count" type="number" class="type-input type-input-sm" />
									</td>
									<td class="py-1.5">
										<button
											type="button"
											class="lucide-x size-4 text-slate-400 hover:text-red-600"
											:aria-label="__('Remove type')"
											@click="removeType(index)"
										/>
									</td>
								</tr>
								<tr v-if="!config.assignment_types.length">
									<td colspan="6" class="py-2 text-slate-400">
										{{ __('No assignment types yet.') }}
									</td>
								</tr>
							</tbody>
						</table>
					</div>
					<Button size="sm" variant="outline" class="mt-2" @click="addType">
						<template #prefix><span class="lucide-plus size-4" /></template>
						{{ __('Add type') }}
					</Button>
				</div>

				<!-- Grade bands -->
				<div class="rounded-lg border border-slate-200 p-4">
					<h3 class="mb-3 text-sm font-semibold text-slate-800">
						{{ __('Grade bands') }}
					</h3>
					<div class="overflow-x-auto">
						<table class="w-full text-sm">
							<thead>
								<tr class="text-left text-slate-500">
									<th class="py-1.5 pr-2 font-medium">{{ __('Min %') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Max %') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Grade') }}</th>
									<th class="py-1.5 pr-2 font-medium">{{ __('Pass') }}</th>
									<th class="py-1.5 font-medium"></th>
								</tr>
							</thead>
							<tbody>
								<tr v-for="(band, index) in config.grade_bands" :key="index" class="border-t border-slate-100">
									<td class="py-1.5 pr-2">
										<input v-model.number="band.min_percent" type="number" class="type-input type-input-sm" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model.number="band.max_percent" type="number" class="type-input type-input-sm" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model="band.grade" class="type-input type-input-sm" :placeholder="__('A')" />
									</td>
									<td class="py-1.5 pr-2">
										<input v-model="band.is_pass" type="checkbox" class="mt-1" />
									</td>
									<td class="py-1.5">
										<button
											type="button"
											class="lucide-x size-4 text-slate-400 hover:text-red-600"
											:aria-label="__('Remove band')"
											@click="removeBand(index)"
										/>
									</td>
								</tr>
								<tr v-if="!config.grade_bands.length">
									<td colspan="5" class="py-2 text-slate-400">
										{{ __('No grade bands yet.') }}
									</td>
								</tr>
							</tbody>
						</table>
					</div>
					<Button size="sm" variant="outline" class="mt-2" @click="addBand">
						<template #prefix><span class="lucide-plus size-4" /></template>
						{{ __('Add band') }}
					</Button>
				</div>

				<div v-if="liveErrors.length" class="rounded-lg border border-red-200 bg-red-50 p-3 text-p-sm text-red-700">
					<div v-for="(err, i) in liveErrors" :key="i" class="flex items-start gap-1.5">
						<span class="lucide-circle-alert size-4 mt-0.5 shrink-0" />
						<span>{{ err }}</span>
					</div>
				</div>
			</div>
		</div>

		<!-- Gradebook -->
		<div class="border border-slate-200 rounded-xl overflow-hidden bg-white shadow-xs">
			<div class="border-b border-slate-200 px-5 py-4">
				<h2 class="text-lg font-bold text-slate-900">{{ __('Gradebook') }}</h2>
				<p class="text-sm text-slate-500">
					{{ __('Per-member assignment records and computed course grades. Edit scores inline and add manual records.') }}
				</p>
			</div>

			<div class="p-5">
				<div v-if="!gradebook.data?.grading_enabled" class="text-p-sm text-slate-500">
					{{ __('Enable course grading and save the configuration above to populate the gradebook.') }}
				</div>
				<div v-else-if="gradebook.loading && !gradebook.data" class="text-p-sm text-slate-500">
					{{ __('Loading gradebook…') }}
				</div>
				<div v-else-if="!gradebook.data.rows.length" class="text-p-sm text-slate-500">
					{{ __('No enrollments yet.') }}
				</div>
				<div v-else class="overflow-x-auto">
					<table class="w-full text-sm">
						<thead>
							<tr class="text-left text-slate-500">
								<th class="py-1.5 pr-3 font-medium">{{ __('Member') }}</th>
								<th class="py-1.5 pr-3 font-medium">{{ __('Percentage') }}</th>
								<th class="py-1.5 pr-3 font-medium">{{ __('Grade') }}</th>
								<th class="py-1.5 pr-3 font-medium">{{ __('Status') }}</th>
								<th class="py-1.5 font-medium"></th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="row in gradebook.data.rows" :key="row.member" class="border-t border-slate-100">
								<td class="py-2 pr-3 font-medium text-slate-800">
									{{ row.full_name || row.member }}
									<span class="block text-xs font-normal text-slate-400">{{ row.member }}</span>
								</td>
								<td class="py-2 pr-3">{{ row.percentage != null ? row.percentage.toFixed(2) + '%' : '—' }}</td>
								<td class="py-2 pr-3">{{ row.grade || '—' }}</td>
								<td class="py-2 pr-3">
									<Badge v-if="row.is_pass != null" :theme="row.is_pass ? 'green' : 'red'" size="sm">
										{{ row.is_pass ? __('Pass') : __('Fail') }}
									</Badge>
									<span v-else class="text-slate-400">—</span>
								</td>
								<td class="py-2 text-right">
									<Button
										size="sm"
										variant="ghost"
										@click="toggleMember(row.member)"
									>
										{{ expandedMember === row.member ? __('Hide records') : __('Records') }}
									</Button>
								</td>
							</tr>
						</tbody>
					</table>
				</div>

				<!-- Expanded member records -->
				<div v-if="expandedRow" class="mt-4 rounded-lg border border-slate-200 p-4">
					<div class="mb-3 text-sm font-semibold text-slate-800">
						{{ __('Records — {0}').format(expandedRow.full_name || expandedRow.member) }}
					</div>
					<div v-if="!expandedRow.records.length" class="text-p-sm text-slate-400 mb-3">
						{{ __('No records for this member yet.') }}
					</div>
					<div v-else class="space-y-2 mb-4">
						<div
							v-for="record in expandedRow.records"
							:key="record.name"
							class="flex flex-wrap items-center gap-2 rounded-lg border border-slate-100 bg-slate-50/50 px-3 py-2"
						>
							<span class="text-p-sm font-medium text-slate-700 min-w-[10rem]">
								{{ record.assignment_title || record.assignment_type_title || '—' }}
							</span>
							<span class="text-p-sm text-slate-500 w-24">
								{{ record.assignment_type_title }}
							</span>
							<input
								v-model.number="record.score"
								type="number"
								step="any"
								class="record-input"
								:aria-label="__('Score')"
							/>
							<span class="text-p-sm text-slate-500">/</span>
							<input
								v-model.number="record.max_score"
								type="number"
								step="any"
								class="record-input"
								:aria-label="__('Max score')"
							/>
							<Badge
								v-if="record.percentage != null"
								theme="gray"
								size="sm"
							>
								{{ record.percentage.toFixed(2) }}%
							</Badge>
							<Badge v-if="record.is_dropped" theme="orange" size="sm">
								{{ __('dropped') }}
							</Badge>
							<div class="ms-auto flex items-center gap-1">
								<Button size="sm" variant="outline" @click="saveRecord(record)">
									{{ __('Save') }}
								</Button>
								<Button size="sm" variant="ghost" theme="red" @click="deleteRecord(record)">
									<template #prefix><span class="lucide-trash-2 size-3.5" /></template>
								</Button>
							</div>
						</div>
					</div>

					<!-- Add manual record -->
					<div class="flex flex-wrap items-end gap-2 border-t border-slate-100 pt-3">
						<div class="flex flex-col gap-1">
							<span class="text-p-sm-medium text-slate-600">{{ __('Category') }}</span>
							<select v-model="newRecord.assignment_type_title" class="record-select">
								<option v-for="at in config.assignment_types" :key="at.title" :value="at.title">
									{{ at.title }}
								</option>
							</select>
						</div>
						<div class="flex flex-col gap-1">
							<span class="text-p-sm-medium text-slate-600">{{ __('Title') }}</span>
							<input v-model="newRecord.assignment_title" class="record-input" :placeholder="__('Assignment title')" />
						</div>
						<div class="flex flex-col gap-1">
							<span class="text-p-sm-medium text-slate-600">{{ __('Score') }}</span>
							<input v-model.number="newRecord.score" type="number" step="any" class="record-input record-input-sm" />
						</div>
						<div class="flex flex-col gap-1">
							<span class="text-p-sm-medium text-slate-600">{{ __('Max') }}</span>
							<input v-model.number="newRecord.max_score" type="number" step="any" class="record-input record-input-sm" />
						</div>
						<Button size="sm" variant="solid" class="ms-2" @click="addRecord(expandedRow.member)">
							<template #prefix><span class="lucide-plus size-3.5" /></template>
							{{ __('Add record') }}
						</Button>
					</div>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { Badge, Button, FormControl, call, createResource, toast } from 'frappe-ui'
import BooleanSwitch from '@/components/Controls/BooleanSwitch.vue'
import { computed, onMounted, reactive, ref } from 'vue'

const props = defineProps({
	courseName: { type: String, required: true },
})

const config = reactive({
	grading_enabled: false,
	grace_period_minutes: 0,
	grade_bands: [],
	assignment_types: [],
})

const saving = ref(false)
const expandedMember = ref(null)
const newRecord = reactive({
	assignment_type_title: '',
	assignment_title: '',
	score: null,
	max_score: 100,
})

const gradebook = createResource({
	url: 'lms.lms.grading.get_gradebook',
	params: { course: props.courseName },
	auto: true,
})

const loadConfig = () => {
	call('lms.lms.grading.get_course_grading', { course: props.courseName })
		.then((data) => {
			config.grading_enabled = Boolean(data.grading_enabled)
			config.grace_period_minutes = data.grace_period_minutes || 0
			config.grade_bands = (data.grade_bands || []).map((band) => ({
				min_percent: band.min_percent ?? 0,
				max_percent: band.max_percent ?? 100,
				grade: band.grade || '',
				is_pass: Boolean(band.is_pass),
			}))
			config.assignment_types = (data.assignment_types || []).map((at) => ({
				title: at.title || '',
				abbreviation: at.abbreviation || '',
				weight: at.weight ?? 0,
				total_count: at.total_count ?? 0,
				droppable_count: at.droppable_count ?? 0,
			}))
		})
		.catch((err) => {
			toast.error(err?.messages?.[0] || err)
		})
}

onMounted(loadConfig)

const addType = () => {
	config.assignment_types.push({
		title: '',
		abbreviation: '',
		weight: 0,
		total_count: 1,
		droppable_count: 0,
	})
}

const removeType = (index) => {
	config.assignment_types.splice(index, 1)
}

const addBand = () => {
	config.grade_bands.push({
		min_percent: 0,
		max_percent: 100,
		grade: '',
		is_pass: true,
	})
}

const removeBand = (index) => {
	config.grade_bands.splice(index, 1)
}

const weightsSum = computed(() =>
	config.assignment_types.reduce((sum, at) => sum + Number(at.weight || 0), 0)
)

const weightsLabel = computed(() =>
	__('Weights: {0}%').format(weightsSum.value)
)

const weightsTheme = computed(() =>
	weightsSum.value === 100 ? 'green' : 'orange'
)

const liveErrors = computed(() => {
	const errors = []
	if (weightsSum.value !== 100) {
		errors.push(__('Assignment type weights must total 100% (currently {0}%).').format(weightsSum.value))
	}
	for (const at of config.assignment_types) {
		if (Number(at.droppable_count || 0) > Number(at.total_count || 0)) {
			errors.push(__('Type "{0}": droppable count cannot exceed the total count.').format(at.title || at.abbreviation))
		}
	}
	for (const band of config.grade_bands) {
		if (Number(band.min_percent ?? 0) >= Number(band.max_percent ?? 0)) {
			errors.push(__('Band "{0}": minimum must be less than maximum.').format(band.grade || '—'))
		}
	}
	if (config.grade_bands.length && !config.grade_bands.some((b) => b.is_pass)) {
		errors.push(__('At least one grade band must be a pass band.'))
	}
	return errors
})

const saveConfig = () => {
	if (liveErrors.value.length) {
		toast.error(
			__('Fix the configuration errors before saving (weights must total 100%).')
		)
		return
	}
	if (saving.value) return
	saving.value = true
	call('lms.lms.grading.save_course_grading', {
		course: props.courseName,
		grade_bands: JSON.stringify(config.grade_bands),
		assignment_types: JSON.stringify(config.assignment_types),
		grace_period_minutes: Number(config.grace_period_minutes || 0),
		grading_enabled: config.grading_enabled,
	})
		.then(() => {
			toast.success(__('Grading configuration saved'))
			loadConfig()
			gradebook.reload()
		})
		.catch((err) => {
			toast.error(err?.messages?.[0] || err)
		})
		.finally(() => {
			saving.value = false
		})
}

const expandedRow = computed(() => {
	if (!expandedMember.value || !gradebook.data) return null
	return (
		gradebook.data.rows.find((row) => row.member === expandedMember.value) || null
	)
})

const toggleMember = (member) => {
	expandedMember.value = expandedMember.value === member ? null : member
	if (config.assignment_types.length) {
		newRecord.assignment_type_title = config.assignment_types[0].title
	}
}

const saveRecord = (record) => {
	call('lms.lms.grading.save_assignment_record', {
		course: props.courseName,
		member: expandedMember.value,
		record: JSON.stringify({
			name: record.name,
			score: Number(record.score || 0),
			max_score: Number(record.max_score || 0),
		}),
	})
		.then(() => {
			toast.success(__('Record updated'))
			gradebook.reload()
		})
		.catch((err) => toast.error(err?.messages?.[0] || err))
}

const addRecord = (member) => {
	if (!newRecord.assignment_type_title) {
		toast.error(__('Add an assignment type first.'))
		return
	}
	call('lms.lms.grading.save_assignment_record', {
		course: props.courseName,
		member,
		record: JSON.stringify({
			assignment_type_title: newRecord.assignment_type_title,
			assignment_title: newRecord.assignment_title || newRecord.assignment_type_title,
			score: Number(newRecord.score || 0),
			max_score: Number(newRecord.max_score || 0),
			source: 'Manual',
			submission_status: 'Graded',
		}),
	})
		.then(() => {
			toast.success(__('Record added'))
			newRecord.score = null
			newRecord.assignment_title = ''
			gradebook.reload()
		})
		.catch((err) => toast.error(err?.messages?.[0] || err))
}

const deleteRecord = (record) => {
	call('lms.lms.grading.delete_assignment_record', { name: record.name })
		.then(() => {
			toast.success(__('Record deleted'))
			gradebook.reload()
		})
		.catch((err) => toast.error(err?.messages?.[0] || err))
}
</script>

<style scoped>
.type-input {
	width: 100%;
	border: 1px solid #e2e8f0;
	border-radius: 0.375rem;
	padding: 0.25rem 0.5rem;
	font-size: 0.875rem;
	color: #1e293b;
	outline: none;
}
.type-input:focus {
	border-color: #3b82f6;
}
.type-input-sm {
	width: 4.5rem;
}
.record-input {
	width: 5.5rem;
	border: 1px solid #e2e8f0;
	border-radius: 0.375rem;
	padding: 0.25rem 0.5rem;
	font-size: 0.875rem;
	color: #1e293b;
	outline: none;
}
.record-input-sm {
	width: 4.5rem;
}
.record-input:focus {
	border-color: #3b82f6;
}
.record-select {
	border: 1px solid #e2e8f0;
	border-radius: 0.375rem;
	padding: 0.25rem 0.5rem;
	font-size: 0.875rem;
	color: #1e293b;
	outline: none;
	min-width: 9rem;
}
</style>