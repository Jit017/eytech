// Simple agent orchestrator to guide the loan journey across discrete stages.
// State machine: collect_basic -> kyc -> underwriting -> sales -> sanction.
// Exposes masterAgent.handleUserMessage(message) returning { replyText, nextState, sideEffects }.

(function() {
  const ALLOWED_CITIES = ['mumbai', 'delhi', 'bangalore', 'hyderabad', 'pune', 'chennai', 'kolkata'];

  const kycAgent = {
    validatePAN(pan) {
      const regex = /^[A-Z]{5}[0-9]{4}[A-Z]$/i;
      return regex.test((pan || '').trim());
    },
    validateDOB(dob) {
      // Accept DD-MM-YYYY or YYYY-MM-DD
      const regex = /^(\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2})$/;
      return regex.test((dob || '').trim());
    },
    validateCity(city) {
      return ALLOWED_CITIES.includes((city || '').toLowerCase());
    },
    handle(input, context) {
      const panMatch = input.match(/([A-Z]{5}[0-9]{4}[A-Z])/i);
      const dobMatch = input.match(/(\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2})/);
      const cityMatch = ALLOWED_CITIES.find((c) => input.toLowerCase().includes(c));

      if (panMatch) context.pan = panMatch[1].toUpperCase();
      if (dobMatch) context.dob = dobMatch[1];
      if (cityMatch) context.city = cityMatch;

      const ready =
        this.validatePAN(context.pan) &&
        this.validateDOB(context.dob) &&
        this.validateCity(context.city);

      if (!ready) {
        const missing = [];
        if (!this.validatePAN(context.pan)) missing.push('PAN');
        if (!this.validateDOB(context.dob)) missing.push('DOB (dd-mm-yyyy)');
        if (!this.validateCity(context.city)) missing.push('city (e.g., Mumbai, Delhi, Bangalore)');

        return {
          replyText: `Thanks. Please share ${missing.join(', ')} to continue KYC.`,
          nextState: 'kyc',
          sideEffects: []
        };
      }

      return {
        replyText: `KYC captured ✅\nPAN: ${context.pan}\nDOB: ${context.dob}\nCity: ${context.city}`,
        nextState: 'underwriting',
        sideEffects: []
      };
    }
  };

  const underwritingAgent = {
    computeMaxEligibleAmount(monthlyIncome, creditScore = 720) {
      // Simple heuristic: higher score gives better multiple on income
      const baseMultiple = creditScore >= 780 ? 25 : creditScore >= 720 ? 20 : 15;
      return Math.round(monthlyIncome * baseMultiple);
    },
    decide(loanAmount, monthlyIncome, creditScore = 720) {
      const maxEligible = this.computeMaxEligibleAmount(monthlyIncome, creditScore);
      const twice = maxEligible * 2;

      let decision = 'approve';
      if (loanAmount > twice) {
        decision = 'reject';
      } else if (loanAmount > maxEligible) {
        decision = 'request_docs';
      }
      return { decision, maxEligible };
    },
    handle(context) {
      const { loanAmount, monthlyIncome, creditScore } = context;
      if (!loanAmount || !monthlyIncome) {
        return {
          replyText: 'To assess eligibility, share your desired loan amount and monthly income.',
          nextState: 'underwriting',
          sideEffects: []
        };
      }

      const { decision, maxEligible } = this.decide(loanAmount, monthlyIncome, creditScore);
      context.maxEligible = maxEligible;
      context.uwDecision = decision;

      return {
        replyText: `Underwriting check:\n- Requested: ₹${loanAmount.toLocaleString()}\n- Max eligible: ₹${maxEligible.toLocaleString()}\nDecision: ${decision === 'approve' ? 'Pre-approved' : decision === 'request_docs' ? 'Need supporting documents' : 'Currently not eligible'}`,
        nextState: 'sales',
        sideEffects: []
      };
    }
  };

  const salesAgent = {
    buildOffer(context) {
      const baseRate = 10.99;
      const rateBump = context.uwDecision === 'request_docs' ? 1.0 : 0;
      const roi = (baseRate + rateBump).toFixed(2);
      const tenureOptions = [12, 24, 36, 60];
      const headline =
        context.uwDecision === 'approve'
          ? 'You are pre-approved 🎉'
          : context.uwDecision === 'request_docs'
          ? 'Conditional approval — need a couple of documents.'
          : 'Not eligible right now.';

      return {
        roi,
        tenureOptions,
        headline
      };
    },
    handle(context) {
      const offer = this.buildOffer(context);
      context.offerROI = offer.roi;
      context.offerTenure = offer.tenureOptions;

      let replyText = `${offer.headline}\nROI starting at ${offer.roi}% p.a.\nAvailable tenures: ${offer.tenureOptions.join(', ')} months.`;
      if (context.uwDecision === 'request_docs') {
        replyText += '\nPlease upload income proof & bank statements to proceed.';
      } else if (context.uwDecision === 'reject') {
        replyText += '\nWe can revisit in 30 days after credit profile improvement.';
      } else {
        replyText += '\nShall I proceed to issue a sanction letter draft?';
      }

      const nextState = context.uwDecision === 'approve' ? 'sanction' : context.uwDecision === 'request_docs' ? 'sales' : 'collect_basic';
      return { replyText, nextState, sideEffects: [] };
    }
  };

  const sanctionLetterAgent = {
    buildSanction(context) {
      const today = new Date().toISOString().slice(0, 10);
      const sanction = {
        status: 'approved',
        applicationId: context.applicationId || 'FA-' + Math.random().toString(36).slice(2, 8).toUpperCase(),
        applicantName: context.name || 'Valued Customer',
        loanAmount: context.loanAmount || 0,
        sanctionedAmount: context.loanAmount || 0,
        interestRate: Number(context.offerROI) || 10.99,
        tenure: (context.offerTenure && context.offerTenure[2]) || 36,
        loanType: context.loanType || 'Personal Loan',
        creditScore: context.creditScore || 720,
        monthlyEMI: Math.round((context.loanAmount || 0) / ((context.offerTenure && context.offerTenure[2]) || 36)) || 0,
        processingFee: Math.round((context.loanAmount || 0) * 0.01),
        disbursementDate: today
      };
      // Persist a simplified application record to the shared store
      try {
        const save = window.finassistDataStore?.saveApplication;
        if (save) {
          save({
            id: sanction.applicationId,
            customerName: sanction.applicantName,
            amount: sanction.sanctionedAmount,
            tenure: sanction.tenure,
            roi: sanction.interestRate,
            emi: sanction.monthlyEMI,
            decision: 'approved',
            createdAt: new Date().toISOString(),
            city: context.city || 'unknown',
            channel: 'web'
          });
        }
      } catch (err) {
        console.error('Failed to save application', err);
      }
      return sanction;
    }
  };

  const masterAgent = {
    state: 'collect_basic',
    context: {
      loanType: 'Personal Loan',
      creditScore: 720
    },
    reset() {
      this.state = 'collect_basic';
      this.context = { loanType: 'Personal Loan', creditScore: 720 };
    },
    parseBasics(message) {
      const amountMatch = message.replace(/[,₹]/g, '').match(/(\d{5,})/);
      if (amountMatch) this.context.loanAmount = parseInt(amountMatch[1], 10);

      const incomeMatch = message.replace(/[,₹]/g, '').match(/income[^0-9]*?(\d{4,})/i);
      if (incomeMatch) this.context.monthlyIncome = parseInt(incomeMatch[1], 10);

      const creditMatch = message.match(/(\d{3})\s*(?:cibil|credit)/i);
      if (creditMatch) this.context.creditScore = parseInt(creditMatch[1], 10);

      const nameMatch = message.match(/i am ([A-Za-z ]+)/i);
      if (nameMatch) this.context.name = nameMatch[1].trim();
    },
    async handleUserMessage(message) {
      let replyText = '';
      let nextState = this.state;
      let sideEffects = [];

      // Local logic only
      if (this.state === 'collect_basic') {
        this.parseBasics(message);
        if (!this.context.loanAmount || !this.context.monthlyIncome) {
          replyText =
            'Welcome to FinAssist AI! Please share your desired loan amount and your monthly income to start.';
          nextState = 'collect_basic';
        } else {
          replyText =
            'Great, noted the basics. Please provide KYC details: PAN, DOB (dd-mm-yyyy), and city (Mumbai/Delhi/Bangalore/Hyderabad/Pune/Chennai/Kolkata).';
          nextState = 'kyc';
        }
      } else if (this.state === 'kyc') {
        const res = kycAgent.handle(message, this.context);
        replyText = res.replyText;
        nextState = res.nextState;
      } else if (this.state === 'underwriting') {
        const res = underwritingAgent.handle(this.context);
        replyText = res.replyText;
        nextState = res.nextState;
      } else if (this.state === 'sales') {
        const res = salesAgent.handle(this.context);
        replyText = res.replyText;
        nextState = res.nextState;

        if (nextState === 'sanction' && this.context.uwDecision === 'approve') {
          const sanctionData = sanctionLetterAgent.buildSanction(this.context);
          sideEffects.push({ type: 'SANCTION_READY', payload: sanctionData });
        }
      } else if (this.state === 'sanction') {
        const sanctionData = sanctionLetterAgent.buildSanction(this.context);
        sideEffects.push({ type: 'SANCTION_READY', payload: sanctionData });
        replyText = 'Sanction draft is ready. You can view/download it now.';
        nextState = 'sanction';
      }

      this.state = nextState;
      return { replyText, nextState, sideEffects };
    }
  };

  // Expose globally for non-module scripts.
  window.masterAgent = masterAgent;
})();

