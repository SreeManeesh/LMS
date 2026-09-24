<template>
	<div class="p-2">
		<div
			class="flex h-12 py-2 items-center rounded-lg"
			:class="isCollapsed ? 'px-0 w-auto justify-center' : 'px-2 w-52'"
		>
			<img
				v-if="branding.data?.banner_image"
				:src="branding.data?.banner_image.file_url"
				class="w-10 h-10 rounded flex-shrink-0"
			/>
			<LMSLogo v-else class="w-10 h-10 rounded flex-shrink-0" />
			<div
				v-if="!isCollapsed"
				class="flex flex-1 flex-col text-start ms-2 min-w-0 duration-300 ease-in-out"
			>
				<div
					v-if="userResource.data"
					class="mt-1 text-sm text-white/60 leading-none truncate"
				>
					{{ convertToTitleCase(userResource.data?.full_name) }}
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { sessionStore } from '@/stores/session'
import { convertToTitleCase } from '@/utils'
import { usersStore } from '@/stores/user'
import LMSLogo from '@/components/Icons/LMSLogo.vue'

const { branding } = sessionStore()
let { userResource } = usersStore()

const props = defineProps({
	isCollapsed: {
		type: Boolean,
		default: false,
	},
})
</script>