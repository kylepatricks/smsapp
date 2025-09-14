# academics/management/commands/generate_missing_pdfs.py
from django.core.management.base import BaseCommand
from academics.models import ReportCard
from django.contrib.auth import get_user_model
from django.utils import timezone
from io import BytesIO
from xhtml2pdf import pisa
from django.template.loader import get_template
from django.conf import settings
import os
import cloudinary.uploader

User = get_user_model()

class Command(BaseCommand):
    help = 'Generate PDFs for report cards that are finalized but missing PDF files'

    def handle(self, *args, **options):
        # Find report cards that are finalized but missing PDFs
        report_cards = ReportCard.objects.filter(is_finalized=True, pdf_file__isnull=True)
        
        self.stdout.write(f"Found {report_cards.count()} report cards needing PDF generation")
        
        # Get an admin user for permissions
        admin_user = User.objects.filter(user_type='admin', is_superuser=True).first()
        if not admin_user:
            self.stdout.write(self.style.ERROR('No admin user found'))
            return
        
        success_count = 0
        for report_card in report_cards:
            try:
                self.generate_pdf_for_report_card(report_card)
                success_count += 1
                self.stdout.write(self.style.SUCCESS(f'Generated PDF for {report_card}'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error generating PDF for {report_card}: {e}'))
        
        self.stdout.write(self.style.SUCCESS(f'Successfully generated {success_count} PDFs'))

    def generate_pdf_for_report_card(self, report_card):
        from academics.models import Grade
        
        # Get grades for this report card period
        grades = Grade.objects.filter(
            student=report_card.student,
            term=report_card.term,
            academic_year=report_card.academic_year
        )
        
        # Calculate statistics
        total_subjects = grades.count()
        total_score = sum(grade.score for grade in grades)
        total_max_score = sum(grade.maximum_score for grade in grades)
        average_percentage = (total_score / total_max_score * 100) if total_max_score > 0 else 0
        
        context = {
            'report_card': report_card,
            'grades': grades,
            'total_subjects': total_subjects,
            'total_score': total_score,
            'total_max_score': total_max_score,
            'average_percentage': average_percentage,
            'school_name': 'Excel International Academy',
            'generation_date': timezone.now().date(),
        }
        
        # Render HTML template
        template = get_template('academics/report_card_pdf.html')
        html = template.render(context)
        
        # Create PDF
        result = BytesIO()
        pdf = pisa.CreatePDF(html, dest=result)
        
        if not pdf.err:
            # Generate filename
            filename = report_card.generate_filename()
            
            # Upload directly to Cloudinary instead of saving locally
            try:
                # Reset buffer position to beginning
                result.seek(0)
                
                # Upload the PDF directly to Cloudinary
                upload_result = cloudinary.uploader.upload(
                    result,  # The file-like object containing PDF data
                    folder="report_cards",  # Cloudinary folder to organize files
                    public_id=filename,  # The name of the file in Cloudinary
                    resource_type="raw",  # CRITICAL: Set to 'raw' for PDF files
                    format="pdf"  # Explicitly specify the format
                )
                
                # Update report card with Cloudinary URL or public_id
                # Option 1: Store the secure URL (recommended for easy access)
                report_card.pdf_file = upload_result['secure_url']
                
                # Option 2: Store the public_id if you need to manipulate the file later
                # report_card.pdf_file = upload_result['public_id']
                
                report_card.save()
                
            except Exception as e:
                # Handle upload error appropriately
                print(f"Error uploading to Cloudinary: {str(e)}")
                # You might want to log this error or show a message to the user