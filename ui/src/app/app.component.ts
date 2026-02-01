import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterOutlet } from '@angular/router';
import { ImageUploadComponent } from './components/image-upload/image-upload.component';
import { SearchResultsComponent } from './components/search-results/search-results.component';
import { StatisticsDashboardComponent } from './components/statistics-dashboard/statistics-dashboard.component';
import { CbirService, SearchResponseItem } from './services/cbir.service';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    RouterOutlet,
    ImageUploadComponent,
    SearchResultsComponent,
    StatisticsDashboardComponent
  ],
  templateUrl: './app.component.html',
  styleUrl: './app.component.scss'
})
export class AppComponent {
  title = 'Radiology CBIR System';
  currentView: 'search' | 'statistics' = 'search';
  
  searchResults: SearchResponseItem[] = [];
  isLoading = false;
  error: string | null = null;

  constructor(private cbirService: CbirService) {}

  onImageSelected(file: File): void {
    // Optional: Handle image selection
    console.log('Image selected:', file.name);
  }

  onSearchRequested(params: {file: File, k: number, modality: string, body_part: string}): void {
    this.isLoading = true;
    this.error = null;
    this.searchResults = [];

    this.cbirService.searchSimilar(
      params.file, 
      params.k, 
      params.modality, 
      params.body_part
    ).subscribe({
      next: (response) => {
        this.searchResults = response.results;
        this.isLoading = false;
      },
      error: (err) => {
        this.error = 'Failed to perform search. Please try again.';
        this.isLoading = false;
        console.error('Search error:', err);
      }
    });
  }

  switchView(view: 'search' | 'statistics'): void {
    this.currentView = view;
  }
}
