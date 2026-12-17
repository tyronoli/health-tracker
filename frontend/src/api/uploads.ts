import { api } from './client'
import type { Upload, UploadKind } from './types'

/** `profileId` is whose file it is: the person being viewed (needs edit access). */
export function uploadFile(file: File, kind: UploadKind, profileId: number) {
  const form = new FormData()
  form.append('kind', kind)
  form.append('profile', String(profileId))
  form.append('file', file, file.name)
  return api<Upload>('/api/uploads/', { method: 'POST', body: form })
}

/** Where an <img> or a link can load the file (the server checks access on every request). */
export const uploadFileUrl = (id: number) => `/api/uploads/${id}/file/`