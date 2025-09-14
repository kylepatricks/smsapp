from django.urls import reverse
from io import BytesIO
from django.utils import timezone
from xhtml2pdf import pisa
from django.template.loader import get_template
from django.conf import settings
import os
import cloudinary.uploader

def get_report_card_link(student, term, academic_year):
    """Safely get report card link or return None if not exists"""
    try:
        from .models import ReportCard
        report_card = ReportCard.objects.get(
            student=student,
            term=term,
            academic_year=academic_year
        )
        return reverse('report_card_detail', args=[report_card.id])
    except ReportCard.DoesNotExist:
        return None
    except Exception:
        return None
    

# academics/utils.py

def generate_pdf_for_report_card(report_card):
    """Generate PDF for a report card (utility function)"""
    from .models import Grade
    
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

        # Update report card with PDF file
        report_card.pdf_file = f'report_cards/{filename}'
        report_card.save()
        return True
    
    return False