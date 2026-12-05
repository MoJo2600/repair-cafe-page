<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { api, asFormData } from '@/api/client'
import { attachmentUrl } from '@/api/documents'
import type { RepairAttachmentResponse as RepairAttachment } from '@/api/types'
import { useAuthStore } from '@/stores/authStore'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import ImageViewerDialog from '@/components/ImageViewerDialog.vue'
import { useToast } from '@/composables/useToast'
import { fileIcon, formatFileSize, isImage } from '@/utils/files'
import { errorMessage } from '@/utils/errors'

/** Generated PDFs plus uploaded files of a repair; uploads and deletes files itself. */
const {
  repairId,
  attachments,
  showTitle = true,
} = defineProps<{
  repairId: number
  attachments: RepairAttachment[]
  /** Off when a surrounding tab already names the section. */
  showTitle?: boolean
}>()

const emit = defineEmits<{
  /** Files were uploaded or deleted; the owner should reload the list. */
  changed: []
}>()

const authStore = useAuthStore()
const toast = useToast()

const pendingFiles = ref<File[]>([])
const uploading = shallowRef(false)
const imageViewerOpen = shallowRef(false)
const selectedImage = ref<{ src: string; alt: string } | null>(null)

const files = computed(() =>
  attachments.map((att) => {
    const image = isImage(att.content_type)
    return {
      ...att,
      url: attachmentUrl(repairId, att.id),
      image,
      icon: fileIcon(att.content_type),
      openIcon: image ? 'mdi-magnify' : 'mdi-download',
      download: image ? undefined : att.original_filename,
      deletable:
        att.attachment_type === 'disclaimer' || att.attachment_type === 'cancellation'
          ? authStore.isAdmin
          : authStore.canDeleteOwnedBy(att.uploaded_by_id),
    }
  })
)

function openImage(src: string, alt: string) {
  selectedImage.value = { src, alt }
  imageViewerOpen.value = true
}

async function upload() {
  if (pendingFiles.value.length === 0) return
  uploading.value = true
  try {
    await api.uploadRepairAttachments(
      { repairId },
      asFormData({
        files: pendingFiles.value,
        attachment_type: 'misc',
        uploaded_by_id: authStore.currentUser?.id,
      })
    )
    pendingFiles.value = []
    toast.success('Dateien hochgeladen')
    emit('changed')
  } catch (err) {
    toast.error('Fehler beim Hochladen: ' + errorMessage(err, 'Unbekannter Fehler'))
  } finally {
    uploading.value = false
  }
}

async function remove(attachmentId: number) {
  try {
    await api.deleteRepairAttachment({ repairId, attachmentId })
    toast.success('Anhang gelöscht')
    emit('changed')
  } catch (err) {
    toast.error('Fehler beim Löschen: ' + errorMessage(err, 'Unbekannter Fehler'))
  }
}
</script>

<template>
  <div>
    <SectionTitle v-if="showTitle" title="Anhänge" icon="mdi-paperclip" />

    <v-row v-if="files.length > 0" density="compact" class="mb-3">
      <v-col v-for="file in files" :key="file.id" cols="12" sm="6" lg="4">
        <v-card class="attachment-card" variant="outlined">
          <button
            v-if="file.image"
            type="button"
            class="attachment-preview"
            :aria-label="`Vergrößern: ${file.original_filename}`"
            @click="openImage(file.url, file.original_filename)"
          >
            <v-img
              :src="file.url"
              :alt="file.original_filename"
              height="280"
              contain
              loading="lazy"
              class="attachment-thumbnail"
            >
              <template #error>
                <div class="attachment-file-fallback">
                  <v-icon :icon="file.icon" size="48" />
                </div>
              </template>
            </v-img>
            <span class="attachment-zoom" aria-hidden="true">
              <v-icon icon="mdi-magnify" size="small" />
            </span>
          </button>
          <a
            v-else
            :href="file.url"
            :download="file.download"
            class="attachment-preview"
            :aria-label="`Herunterladen: ${file.original_filename}`"
          >
            <div class="attachment-file-fallback">
              <v-icon :icon="file.icon" size="48" />
            </div>
          </a>

          <v-card-text class="pb-1">
            <div class="text-body-medium text-high-emphasis text-truncate">
              {{ file.original_filename }}
            </div>
            <div class="text-body-small text-medium-emphasis">
              {{ formatFileSize(file.size) }}
            </div>
          </v-card-text>

          <v-card-actions class="pt-0">
            <v-spacer />
            <v-btn
              :icon="file.openIcon"
              variant="text"
              size="small"
              :href="file.image ? undefined : file.url"
              :download="file.image ? undefined : file.download"
              :aria-label="`${file.image ? 'Vergrößern' : 'Herunterladen'}: ${file.original_filename}`"
              @click="file.image && openImage(file.url, file.original_filename)"
            />
            <v-btn
              v-if="file.deletable"
              icon="mdi-delete"
              variant="text"
              size="small"
              color="error"
              :aria-label="`Löschen: ${file.original_filename}`"
              @click="remove(file.id)"
            />
          </v-card-actions>
        </v-card>
      </v-col>
    </v-row>

    <v-file-upload
      v-model="pendingFiles"
      multiple
      inset-file-list
      show-size
      clearable
      title="Neue Anhänge hochladen"
      subtitle="Bilder, PDFs oder andere Dateien ablegen"
      browse-text="Durchsuchen"
    ></v-file-upload>
    <div v-if="pendingFiles.length > 0" class="d-flex justify-end mt-2">
      <v-btn color="primary" :loading="uploading" prepend-icon="mdi-upload" @click="upload">
        Hochladen
      </v-btn>
    </div>

    <ImageViewerDialog
      v-model="imageViewerOpen"
      :src="selectedImage?.src ?? null"
      :alt="selectedImage?.alt"
    />
  </div>
</template>

<style scoped>
.attachment-card {
  height: 100%;
  overflow: hidden;
}

.attachment-preview {
  position: relative;
  display: block;
  width: 100%;
  padding: 0;
  text-align: inherit;
  color: inherit;
  text-decoration: none;
  cursor: zoom-in;
  background: transparent;
  border: 0;
}

.attachment-thumbnail {
  min-height: 280px;
}

.attachment-preview[href] {
  cursor: pointer;
}

.attachment-zoom {
  position: absolute;
  top: 8px;
  right: 8px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  color: white;
  background: rgba(0, 0, 0, 0.58);
  border-radius: 50%;
}

.attachment-file-fallback {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 120px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}
</style>
