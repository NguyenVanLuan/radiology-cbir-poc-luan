import { Component, EventEmitter, Output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

@Component({
  selector: 'app-image-upload',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './image-upload.component.html',
  styleUrls: ['./image-upload.component.scss']
})
export class ImageUploadComponent {
  @Output() imageSelected = new EventEmitter<File>();
  @Output() searchRequested = new EventEmitter<{file: File, k: number, modality: string, body_part: string}>();

  selectedFile: File | null = null;
  imagePreview: string | null = null;
  k = 10;
  modality = 'XR';
  bodyPart = 'CHEST';

  modalities = ['XR', 'CT', 'MRI', 'US'];
  bodyParts = ['CHEST', 'ABDOMEN', 'SKULL', 'SPINE', 'PELVIS', 'EXTREMITY'];

  onFileSelected(event: any): void {
    const file = event.target.files[0];
    if (file && file.type.startsWith('image/')) {
      this.selectedFile = file;
      this.imagePreview = URL.createObjectURL(file);
      this.imageSelected.emit(file);
    } else {
      alert('Please select a valid image file');
    }
  }

  onSearch(): void {
    if (this.selectedFile) {
      this.searchRequested.emit({
        file: this.selectedFile,
        k: this.k,
        modality: this.modality,
        body_part: this.bodyPart
      });
    } else {
      alert('Please select an image first');
    }
  }

  clearImage(): void {
    this.selectedFile = null;
    this.imagePreview = null;
    if (this.imagePreview) {
      URL.revokeObjectURL(this.imagePreview);
    }
  }
}
