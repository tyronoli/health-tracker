import { useMutation } from '@tanstack/react-query'
import { uploadFile } from '../api/uploads'
import type { UploadKind } from '../api/types'
import { shrinkImage } from '../lib/image'

/** Shrinks the image if needed, then uploads it for the given profile. */
export function useUploadFile(profileId: number) {
  return useMutation({
    mutationFn: async ({ file, kind }: { file: File; kind: UploadKind }) =>
      uploadFile(await shrinkImage(file), kind, profileId),
  })
}