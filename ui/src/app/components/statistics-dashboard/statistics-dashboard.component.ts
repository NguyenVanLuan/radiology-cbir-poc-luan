import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { CbirService, Statistics } from '../../services/cbir.service';

@Component({
  selector: 'app-statistics-dashboard',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './statistics-dashboard.component.html',
  styleUrls: ['./statistics-dashboard.component.scss']
})
export class StatisticsDashboardComponent implements OnInit {
  statistics: Statistics | null = null;
  loading = false;
  error: string | null = null;

  constructor(private cbirService: CbirService) {}

  ngOnInit(): void {
    this.loadStatistics();
  }

  loadStatistics(): void {
    this.loading = true;
    this.error = null;
    
    this.cbirService.getStatistics().subscribe({
      next: (data) => {
        this.statistics = data;
        this.loading = false;
      },
      error: (err) => {
        this.error = 'Failed to load statistics';
        this.loading = false;
        console.error('Error loading statistics:', err);
      }
    });
  }

  getPercentage(value: number, total: number): number {
    return total > 0 ? Math.round((value / total) * 100) : 0;
  }

  getBarWidth(value: number, maxValue: number): string {
    return `${Math.min((value / maxValue) * 100, 100)}%`;
  }
}
