const MESSAGES = {
  invalid_credentials: "That email and password don’t match. Check both, or reset your password.",
  email_not_confirmed: "Confirm your email first. The link is in the message we sent when you signed up.",
  user_already_exists: "There’s already an account with this email. Log in instead.",
  same_password: "That’s your current password. Choose a different one.",
  over_email_send_rate_limit: "Too many emails were sent recently. Wait a while, then try again.",
  over_request_rate_limit: "Too many attempts. Wait a few minutes, then try again.",
  email_address_not_authorized: "Sift’s email service isn’t set up to send to this address yet.",
  session_expired: "This reset link has expired. Ask for a new one.",
  session_not_found: "This reset link has expired. Ask for a new one.",
};

export const authErrorMessage = (error) =>
  MESSAGES[error?.code] || error?.message || "Sift couldn’t complete that request. Try again.";
