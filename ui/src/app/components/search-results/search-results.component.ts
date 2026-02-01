import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { SearchResponseItem } from '../../services/cbir.service';

@Component({
  selector: 'app-search-results',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './search-results.component.html',
  styleUrls: ['./search-results.component.scss']
})
export class SearchResultsComponent {
  @Input() results: SearchResponseItem[] = [];
  @Input() loading = false;
  @Input() error: string | null = null;
  
  imageLoading: { [key: string]: boolean } = {};

  getDistanceColor(distance: number): string {
    if (distance < 0.5) return '#28a745'; // Green - very similar
    if (distance < 1.0) return '#ffc107'; // Yellow - moderately similar
    return '#dc3545'; // Red - less similar
  }

  getSimilarityLabel(distance: number): string {
    if (distance < 0.5) return 'Very Similar';
    if (distance < 1.0) return 'Moderately Similar';
    return 'Less Similar';
  }

  onImageLoad(event: any): void {
    const seriesUid = event.target.src.split('/').pop();
    this.imageLoading[seriesUid] = false;
  }

  onImageError(event: any): void {
    const seriesUid = event.target.src.split('/').pop();
    this.imageLoading[seriesUid] = false;
    // You could set a fallback image here if needed
    console.error('Failed to load image:', event.target.src);
  }
}
