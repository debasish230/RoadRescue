from django.core.mail import send_mail
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

def send_otp_email(email, otp, purpose='verify'):
    """
    Sends a 6-digit OTP to the user's email address based on purpose.
    """
    if purpose == 'reset':
        subject = 'RoadRescue Password Reset'
        message = f'''
        Hello,

        We received a request to reset your RoadRescue password.

        Your password reset code is: {otp}

        This code will expire in 10 minutes. If you did not request this, please ignore this email.

        Stay safe on the road,
        The RoadRescue Team
        '''
    else:
        subject = 'Your RoadRescue Verification Code'
        message = f'''
        Hello,

        Thank you for joining RoadRescue! 

        Your verification code is: {otp}

        This code will expire in 10 minutes. Please enter it on the website to verify your account.

        If you did not request this code, please ignore this email.

        Stay safe on the road,
        The RoadRescue Team
        '''
        
    from_email = settings.DEFAULT_FROM_EMAIL
    
    try:
        send_mail(
            subject,
            message,
            from_email,
            [email],
            fail_silently=False,
        )
        logger.info(f"OTP ({purpose}) sent to {email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send OTP ({purpose}) to {email}: {str(e)}")
        return False
