import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export interface SearchResponseItem {
  id: number;
  file_name: string;
  diagnosis: string | null;
  modality: string | null;
  body_part: string | null;
  distance: number;
  series_uid: string;
}

export interface SearchResponse {
  results: SearchResponseItem[];
}

export interface UploadResponse {
  success: boolean;
  message: string;
  data: {
    id: number;
    series_uid: string;
    file_name: string;
    diagnosis: string | null;
    modality: string;
    body_part: string;
    upload_time: string;
    embedding_generated: boolean;
    embedding_dimension: number;
  };
}

export interface Statistics {
  total_studies: number;
  total_images: number;
  modalities: { [key: string]: number };
  body_parts: { [key: string]: number };
  common_diagnoses: Array<{ name: string; count: number }>;
}

export interface MockImage {
  id: number;
  filename: string;
  url: string;
}

@Injectable({
  providedIn: 'root'
})
export class CbirService {
  private baseUrl = 'http://localhost:8000';

  constructor(private http: HttpClient) {}

  // Real endpoints
  searchSimilar(file: File, k: number = 10, modality: string = 'XR', body_part: string = 'CHEST'): Observable<SearchResponse> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('k', k.toString());
    formData.append('modality', modality);
    formData.append('body_part', body_part);
    
    return this.http.post<SearchResponse>(`${this.baseUrl}/search`, formData);
  }

  uploadImage(file: File, diagnosis?: string, modality?: string, body_part?: string): Observable<UploadResponse> {
    const formData = new FormData();
    formData.append('file', file);
    if (diagnosis) formData.append('diagnosis', diagnosis);
    if (modality) formData.append('modality', modality);
    if (body_part) formData.append('body_part', body_part);
    
    return this.http.post<UploadResponse>(`${this.baseUrl}/upload`, formData);
  }

  getStatistics(): Observable<Statistics> {
    return this.http.get<Statistics>(`${this.baseUrl}/statistics-mock`);
  }

  getMockImages(): Observable<{ images: MockImage[] }> {
    return this.http.get<{ images: MockImage[] }>(`${this.baseUrl}/mock-images`);
  }

  getMockImageUrl(imageId: number): string {
    return `${this.baseUrl}/mock-image/${imageId}`;
  }

  getModalities(): Observable<{ modalities: string[] }> {
    return this.http.get<{ modalities: string[] }>(`${this.baseUrl}/modalities-mock`);
  }

  getBodyParts(): Observable<{ body_parts: string[] }> {
    return this.http.get<{ body_parts: string[] }>(`${this.baseUrl}/body-parts-mock`);
  }

  getDiagnoses(): Observable<{ diagnoses: string[] }> {
    return this.http.get<{ diagnoses: string[] }>(`${this.baseUrl}/diagnoses-mock`);
  }

  healthCheck(): Observable<{ status: string }> {
    return this.http.get<{ status: string }>(`${this.baseUrl}/health`);
  }

  // Mock endpoints (for testing without database)
  searchSimilarMock(file: File, k: number = 10, modality: string = 'XR', body_part: string = 'CHEST'): Observable<SearchResponse> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('k', k.toString());
    formData.append('modality', modality);
    formData.append('body_part', body_part);
    
    return this.http.post<SearchResponse>(`${this.baseUrl}/search-mock`, formData);
  }

  uploadImageMock(file: File, diagnosis?: string, modality?: string, body_part?: string): Observable<UploadResponse> {
    const formData = new FormData();
    formData.append('file', file);
    if (diagnosis) formData.append('diagnosis', diagnosis);
    if (modality) formData.append('modality', modality);
    if (body_part) formData.append('body_part', body_part);
    
    return this.http.post<UploadResponse>(`${this.baseUrl}/upload-mock`, formData);
  }
}
